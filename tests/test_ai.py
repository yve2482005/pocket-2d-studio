"""AI subsystem tests: offline planner, validator, router fallback,
Gemini adapter with mocked network, local-model placeholder, and
plan -> real animation conversion."""
import io, json, socket, unittest, urllib.error
from ai.offline_planner import OfflinePlanner
from ai.plan_validator import validate_plan, parse_plan_json
from ai.ai_router import AIRouter
from ai.gemini_adapter import GeminiAdapter, GeminiError
from ai.local_model_adapter import LocalModelAdapter, LocalModelUnavailable
from ai.plan_adapter import plan_to_project
from engine.renderer import Renderer

def _valid_plan():
    return {"version": 1,
            "canvas": {"width": 720, "height": 1280, "background": "#171B26"},
            "fps": 24, "duration_frames": 72,
            "characters": [{"id": "hero", "kind": "stickman",
                            "x": 0.5, "y": 0.75, "scale": 1.0}],
            "actions": [{"character_id": "hero", "type": "run",
                         "start_frame": 0, "duration_frames": 36,
                         "direction": "right", "intensity": 0.8}],
            "notes": "test"}

class TestOfflinePlanner(unittest.TestCase):
    def test_prompt_to_plan_sequence(self):
        plan = OfflinePlanner().plan("run then jump and land, then wave")
        types = [a["type"] for a in plan["actions"]]
        self.assertEqual(types, ["run", "jump", "land", "wave"])
        starts = [a["start_frame"] for a in plan["actions"]]
        self.assertEqual(starts, sorted(starts))
        self.assertEqual(plan["duration_frames"],
                         starts[-1] + plan["actions"][-1]["duration_frames"])
    def test_every_supported_action(self):
        for word in ("idle", "walk", "run", "jump", "wave", "fall",
                     "land", "punch"):
            plan = OfflinePlanner().plan(f"please {word} now")
            self.assertIn(word, [a["type"] for a in plan["actions"]], word)
    def test_unknown_and_empty_safe_default(self):
        for prompt in ("", "   ", "quantum bananas everywhere"):
            plan = OfflinePlanner().plan(prompt)
            self.assertTrue(plan["actions"])
            self.assertIn("default", plan["notes"].lower())
    def test_oversized_prompt_truncated(self):
        plan = OfflinePlanner().plan("walk " * 500)
        self.assertTrue(plan["actions"])
    def test_direction_and_intensity(self):
        plan = OfflinePlanner().plan("walk left slowly")
        self.assertEqual(plan["actions"][0]["direction"], "left")
        self.assertLess(plan["actions"][0]["intensity"], 1.0)

class TestValidator(unittest.TestCase):
    def test_valid_plan_passes(self):
        plan, errors = validate_plan(_valid_plan())
        self.assertEqual(errors, []); self.assertIsNotNone(plan)
    def test_invalid_action_rejected(self):
        data = _valid_plan(); data["actions"][0]["type"] = "explode"
        plan, errors = validate_plan(data)
        self.assertIsNone(plan); self.assertTrue(errors)
    def test_unknown_character_and_fields_rejected(self):
        data = _valid_plan(); data["actions"][0]["character_id"] = "ghost"
        self.assertIsNone(validate_plan(data)[0])
        data = _valid_plan(); data["evil"] = "__import__('os')"
        self.assertIsNone(validate_plan(data)[0])
        data = _valid_plan(); data["actions"][0]["code"] = "print(1)"
        self.assertIsNone(validate_plan(data)[0])
    def test_limits_enforced(self):
        data = _valid_plan(); data["characters"][0]["x"] = 1.5
        self.assertIsNone(validate_plan(data)[0])
        data = _valid_plan(); data["fps"] = 60
        self.assertIsNone(validate_plan(data)[0])
        data = _valid_plan(); data["duration_frames"] = 99999
        self.assertIsNone(validate_plan(data)[0])
        data = _valid_plan(); data["canvas"]["background"] = "red"
        self.assertIsNone(validate_plan(data)[0])
        data = _valid_plan(); data["actions"][0]["start_frame"] = 60
        self.assertIsNone(validate_plan(data)[0])  # extends past duration
    def test_malformed_and_oversized_json(self):
        self.assertIsNone(parse_plan_json("{not json")[0])
        self.assertIsNone(parse_plan_json("x" * 70000)[0])
        plan, errors = parse_plan_json("```json\n" + json.dumps(_valid_plan()) + "\n```")
        self.assertEqual(errors, [])

class _FakeResponse:
    def __init__(self, payload): self.payload = payload
    def read(self, n=-1): return self.payload[:n] if n > 0 else self.payload
    def __enter__(self): return self
    def __exit__(self, *a): return False

def _gemini_payload(plan):
    return json.dumps({"candidates": [{"content": {"parts": [
        {"text": json.dumps(plan)}]}}]}).encode()

class TestGeminiAdapter(unittest.TestCase):
    def test_success_with_mock(self):
        seen = {}
        def opener(request, timeout=None):
            seen["url"] = request.full_url
            seen["headers"] = dict(request.header_items())
            return _FakeResponse(_gemini_payload(_valid_plan()))
        adapter = GeminiAdapter(api_key="test-key", opener=opener)
        plan = adapter.plan("run")
        self.assertEqual(plan["actions"][0]["type"], "run")
        self.assertIn("gemini-2.5-flash:generateContent", seen["url"])
        self.assertNotIn("test-key", seen["url"])  # key in header, not URL
    def test_quota_timeout_network_invalid(self):
        def quota(request, timeout=None):
            raise urllib.error.HTTPError(request.full_url, 429, "quota", {}, None)
        with self.assertRaises(GeminiError) as ctx:
            GeminiAdapter(api_key="k", opener=quota).plan("run")
        self.assertEqual(ctx.exception.kind, "quota")
        def timeout(request, timeout=None):
            raise socket.timeout()
        with self.assertRaises(GeminiError) as ctx:
            GeminiAdapter(api_key="k", opener=timeout).plan("run")
        self.assertEqual(ctx.exception.kind, "timeout")
        def bad_json(request, timeout=None):
            return _FakeResponse(_gemini_payload({"version": 99}))
        with self.assertRaises(GeminiError) as ctx:
            GeminiAdapter(api_key="k", opener=bad_json).plan("run")
        self.assertEqual(ctx.exception.kind, "invalid")
    def test_missing_key_is_config_error(self):
        with self.assertRaises(GeminiError) as ctx:
            GeminiAdapter(api_key="").plan("run")
        self.assertEqual(ctx.exception.kind, "config")

class TestRouter(unittest.TestCase):
    def test_offline_default(self):
        result = AIRouter({}).plan("walk and wave")
        self.assertEqual(result.source, "offline")
        self.assertFalse(result.used_fallback)
    def test_gemini_failure_falls_back_honestly(self):
        def quota(request, timeout=None):
            raise urllib.error.HTTPError(request.full_url, 429, "quota", {}, None)
        router = AIRouter({"fallback_to_offline": True},
                          gemini=GeminiAdapter(api_key="k", opener=quota))
        result = router.plan("run then jump", mode="gemini")
        self.assertEqual(result.source, "offline-fallback")
        self.assertTrue(result.used_fallback)
        self.assertIn("not Gemini output", result.warnings[0])
        self.assertEqual([a["type"] for a in result.plan["actions"]],
                         ["run", "jump"])
    def test_local_model_not_configured(self):
        adapter = LocalModelAdapter()
        self.assertFalse(adapter.is_configured())
        self.assertIn("not configured", adapter.status())
        with self.assertRaises(LocalModelUnavailable):
            adapter.plan("run")
        result = AIRouter({}).plan("run", mode="local")
        self.assertEqual(result.source, "offline-fallback")

class TestPlanToAnimation(unittest.TestCase):
    def test_plan_becomes_real_animation(self):
        plan = OfflinePlanner().plan("run then jump and land")
        project = plan_to_project(plan)
        hero = [o for o in project.scenes[0].objects
                if o.kind == "character"][0]
        self.assertIsInstance(hero.procedural, list)
        self.assertEqual([c["name"] for c in hero.procedural],
                         ["run", "jump", "land"])
        # Character actually travels and poses change over time.
        x0 = hero.evaluated(0)["x"]; x1 = hero.evaluated(35)["x"]
        self.assertGreater(x1, x0 + 100)
        joints_a = hero.evaluated(6)["joints"]
        joints_b = hero.evaluated(18)["joints"]
        self.assertNotEqual(joints_a, joints_b)
        # Renders at multiple timestamps without error, frames differ.
        renderer = Renderer(project)
        f1 = renderer.render_frame(10, 180, 320).tobytes()
        f2 = renderer.render_frame(50, 180, 320).tobytes()
        self.assertNotEqual(f1, f2)
        self.assertEqual(project.total_frames, plan["duration_frames"])
    def test_baked_action_in_plan(self):
        plan = OfflinePlanner().plan("sit then wave")
        project = plan_to_project(plan)
        hero = [o for o in project.scenes[0].objects
                if o.kind == "character"][0]
        self.assertTrue(any(hero.keyframes.values()))  # sit baked
        Renderer(project).render_frame(30, 180, 320)
if __name__ == "__main__":
    unittest.main()
