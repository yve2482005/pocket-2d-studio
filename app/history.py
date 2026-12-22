"""Undo/redo via project JSON snapshots (bounded)."""
import copy
class History:
    def __init__(self, limit=60):
        self.limit = limit; self._undo = []; self._redo = []
    def push(self, project_dict):
        self._undo.append(copy.deepcopy(project_dict))
        if len(self._undo) > self.limit:
            self._undo.pop(0)
        self._redo.clear()
    def undo(self, current_dict):
        if not self._undo: return None
        self._redo.append(copy.deepcopy(current_dict))
        return self._undo.pop()
    def redo(self, current_dict):
        if not self._redo: return None
        self._undo.append(copy.deepcopy(current_dict))
        return self._redo.pop()
    @property
    def can_undo(self): return bool(self._undo)
    @property
    def can_redo(self): return bool(self._redo)
