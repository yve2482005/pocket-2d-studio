"""Pocket 2D Studio entry point.

GUI:      python main.py                (requires Kivy)
Headless: python main.py --export-sample out.mp4 [--width 720 --height 1280]
          python main.py --export-sample out.gif
"""
import argparse, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def headless_export(out_path, width, height):
    from tools.make_sample import build_sample_project, SAMPLE_DIR
    project = build_sample_project()
    if out_path.lower().endswith(".gif"):
        from export.gif_exporter import export_gif
        result = export_gif(project, out_path, width // 2, height // 2,
                            base_dir=SAMPLE_DIR)
    else:
        from export.mp4_exporter import export_mp4
        result = export_mp4(project, out_path, width, height,
                            base_dir=SAMPLE_DIR)
    print("Exported:", result)
    return result

def run_gui():
    try:
        from kivy.app import App
    except ImportError:
        print("Kivy is not installed in this environment.")
        print("Install:  pip install kivy pillow   (desktop dev)")
        print("Android:  see docs/INSTALL_ANDROID.md / docs/BUILD_APK.md")
        print("Headless test:  python main.py --export-sample sample.mp4")
        return 1
    from ui.main_screen import MainScreen
    class Pocket2DStudioApp(App):
        title = "Pocket 2D Studio"
        def build(self):
            return MainScreen()
        def on_pause(self):
            from storage.autosave import write_autosave
            from app.config import data_dir
            try:
                screen = self.root
                write_autosave(screen.state.project, data_dir())
            except Exception:
                pass
            return True
        def on_resume(self):
            # Autosave from on_pause remains available via recovery;
            # playback state is preserved by the player object.
            pass
    Pocket2DStudioApp().run()
    return 0

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--export-sample", metavar="PATH")
    parser.add_argument("--prompt", metavar="TEXT",
                        help="Offline AI prompt -> animation (with --export)")
    parser.add_argument("--export", metavar="PATH")
    parser.add_argument("--ai-mode", default="offline",
                        choices=["offline", "gemini", "local"])
    parser.add_argument("--width", type=int, default=720)
    parser.add_argument("--height", type=int, default=1280)
    args = parser.parse_args()
    if args.prompt:
        from ai.ai_router import AIRouter
        from ai.plan_adapter import plan_to_project
        from ai.settings import load_settings
        result = AIRouter(load_settings()).plan(args.prompt, mode=args.ai_mode)
        print(f"Plan source: {result.source}")
        for warning in result.warnings:
            print("Warning:", warning)
        print("Notes:", result.plan.get("notes", ""))
        project = plan_to_project(result.plan)
        out = args.export or "ai_animation.mp4"
        if out.lower().endswith(".gif"):
            from export.gif_exporter import export_gif
            print(export_gif(project, out, 360, 640))
        else:
            from export.mp4_exporter import export_mp4
            print(export_mp4(project, out, args.width, args.height))
    elif args.export_sample:
        headless_export(args.export_sample, args.width, args.height)
    else:
        sys.exit(run_gui())
