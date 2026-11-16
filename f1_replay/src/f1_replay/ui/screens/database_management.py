"""First-pass database management UI using existing repository operations."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from typing import ClassVar

import pygame

from f1_replay.database.config import DatabaseConfig
from f1_replay.database.management import delete_session, list_sessions
from f1_replay.ui.screens.database_popups import delete_popup, rebuild_popup


# 
# - settings.py ("from f1_replay.ui.screens.database_management import DatabaseManagementPanel")


class DatabaseManagementPanel:
    SEARCH = pygame.Rect(560, 230, 760, 60)
    BUTTONS: ClassVar[dict] = {
        "search": (pygame.Rect(1340, 230, 190, 60), "SEARCH"),
        "refresh": (pygame.Rect(1550, 230, 210, 60), "REFRESH"),
        "previous": (pygame.Rect(1320, 895, 200, 50), "PREVIOUS"),
        "next": (pygame.Rect(1540, 895, 220, 50), "NEXT"),
        "rebuild": (pygame.Rect(560, 825, 280, 50), "REBUILD SELECTED"),
        "delete": (pygame.Rect(860, 825, 280, 50), "DELETE SELECTED"),
    }

    def __init__(self):
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="database-management")
        self.future = None
        self.rows = ()
        self.query = ""
        self.field = "race"
        self.offset = 0
        self.selected = None
        self.confirm_delete = False
        self.confirm_rebuild = False
        self.message = "Search by Grand Prix name, or Refresh to see saved sessions."
        self.config_path = None
        self.rebuild_plan = None
        self.focused = False
        self.hovered = None
        self.pressed = None
        self._deleting = False

    @property
    def modal(self):
        return self.confirm_delete or self.confirm_rebuild

    def close(self):
        self.executor.shutdown(wait=False, cancel_futures=True)

    def refresh(self, path):
        if self.future is not None:
            return
        self.selected = None
        self.confirm_delete = self.confirm_rebuild = False
        if path != self.config_path:
            self.rows = ()
            self.offset = 0
        self.config_path = path
        if path is None:
            self.message = "Select a project folder in General first."
            return
        self.message = "Loading saved sessions..."
        self.future = self.executor.submit(self._list, path, self.query, "race", self.offset)

    @staticmethod
    def _list(path, query, field, offset):
        return list_sessions(DatabaseConfig.from_file(path), query, field=field, offset=offset, include_sizes=True)

    @staticmethod
    def _delete(path, row):
        delete_session(DatabaseConfig.from_file(path), row)

    def update(self):
        if self.future is None or not self.future.done():
            return
        future, self.future = self.future, None
        deleting, self._deleting = self._deleting, False
        try:
            result = future.result()
            if deleting:
                self.offset = 0
                self.refresh(self.config_path)
                return
            self.rows = result
            self.message = f"Page {self.offset // 8 + 1} / {len(result)} sessions shown." if result else "No saved sessions match this search."
        except (OSError, RuntimeError, ValueError, TypeError):
            self.message = "Operation failed. Check the connection in General, then refresh."
        self.selected = None
        self.confirm_delete = self.confirm_rebuild = False

    def enabled(self, control):
        if control == "cancel":
            return True
        if self.future is not None:
            return False
        if control in ("delete", "rebuild"):
            return self.selected is not None
        if control == "previous":
            return self.offset > 0
        if control == "next":
            return len(self.rows) == 8
        return True

    def control_at(self, pos, owner, size):
        def hit(rect):
            return owner._transform_rect(rect, size).collidepoint(pos)
        if self.modal:
            popup = delete_popup if self.confirm_delete else rebuild_popup
            if hit(pygame.Rect(popup.CANCEL_RECT)):
                return "cancel"
            if hit(pygame.Rect(popup.CONFIRM_RECT)):
                return "confirm"
            return None
        if hit(self.SEARCH):
            return "input"
        for name, (rect, _) in self.BUTTONS.items():
            if hit(rect):
                return name
        for i in range(len(self.rows)):
            if hit(pygame.Rect(560, 345 + i * 57, 1200, 50)):
                return f"row:{i}"
        return None

    def activate(self, control, owner):
        if control == "cancel":
            self.confirm_delete = self.confirm_rebuild = False
            self.pressed = self.hovered = None
            self.rebuild_plan = None
            self.focused = False
            return
        if not self.enabled(control):
            return
        if control == "confirm" and self.modal and self.selected is not None:
            if self.confirm_delete:
                self._deleting = True
                self.future = self.executor.submit(self._delete, self.config_path, self.selected)
                self.message = "Deleting selected saved session..."
            else:
                self.rebuild_plan = replace(self.selected.plan(), save_requested=True, refresh_requested=True)
            self.confirm_delete = self.confirm_rebuild = False
        elif control in ("delete", "rebuild"):
            self.confirm_delete = control == "delete"
            self.confirm_rebuild = control == "rebuild"
            self.focused = False
        elif control in ("search", "refresh", "previous", "next"):
            self.offset = max(0, self.offset - 8) if control == "previous" else self.offset + 8 if control == "next" else 0
            self.refresh(owner.database_config_path)
        elif control and control.startswith("row:"):
            self.selected = self.rows[int(control.split(":")[1])]
            self.focused = False

    def handle_event(self, event, owner, size):
        """Return whether Settings should stop processing this event."""
        if event.type == pygame.KEYDOWN:
            if self.modal:
                if event.key == pygame.K_ESCAPE:
                    self.activate("cancel", owner)
                # Confirm is deliberately clicked; Enter cannot accidentally delete.
                return True
            if event.key == pygame.K_TAB:
                self.focused = not self.focused
                return True
            if self.focused:
                if event.key == pygame.K_ESCAPE:
                    self.focused = False
                elif event.key == pygame.K_RETURN:
                    self.activate("search", owner)
                elif event.key == pygame.K_BACKSPACE:
                    self.query = self.query[:-1]
                elif getattr(event, "unicode", "").isprintable() and len(self.query) < 100:
                    self.query += event.unicode
                return True
            return False
        if event.type == pygame.MOUSEMOTION:
            self.hovered = self.control_at(event.pos, owner, size)
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.pressed = self.control_at(event.pos, owner, size)
            if not self.modal:
                self.focused = self.pressed == "input"
        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            target = self.control_at(event.pos, owner, size)
            if target and target == self.pressed:
                self.activate(target, owner)
            self.pressed = None
            return bool(target) or self.modal
        return self.modal

    def draw(self, surface, owner, scale, ox, oy):
        def rect(design):
            return owner._scale_rect(pygame.Rect(design), scale, ox, oy)
        def copy(value, x, y, width=1160, size=20, colour=(240, 240, 240)):
            owner._draw_text_in_rect(surface, value, rect((x, y, width, 32)), max(9, round(size * scale)), colour)
        def pill(design, colour=(23, 23, 23)):
            pygame.draw.rect(surface, colour, rect(design), border_radius=max(8, round(14 * scale)))
        def button(design, label, name):
            enabled = self.enabled(name)
            target = rect(design)
            pill(design, (82, 3, 10) if enabled and self.hovered == name else (15, 15, 17))
            pygame.draw.rect(surface, (255, 35, 35) if enabled else (70, 73, 80), target, max(1, round(scale)), border_radius=max(8, round(14 * scale)))
            font = owner._font(max(9, round(17 * scale)))
            text = font.render(label, True, (240, 240, 240) if enabled else (115, 120, 130))
            surface.blit(text, text.get_rect(center=target.center))
        owner._draw_text(surface, "DATABASE MANAGEMENT", (560, 120), 42, (255, 255, 255), scale, ox, oy)
        copy("Manage saved replays. Sizes estimate stored row data, excluding indexes and caches.", 560, 182)
        pill(self.SEARCH)
        if self.focused:
            pygame.draw.rect(surface, (255, 35, 35), rect(self.SEARCH), max(1, round(scale)), border_radius=max(8, round(14 * scale)))
        copy((self.query[-55:] + " |") if self.focused else self.query or "Search Grand Prix name...", 585, 244, 700)
        for name, (design, label) in self.BUTTONS.items():
            button(design, label, name)
        copy(self.message, 560, 303, size=17, colour=(185, 190, 204))
        for i, row in enumerate(self.rows):
            y = 345 + i * 57
            pill((560, y, 1200, 50), (53, 20, 24) if row == self.selected else (23, 23, 23))
            copy(row.event_name, 580, y + 8, 590, 19)
            copy(str(row.season), 1190, y + 8, 90, 18)
            copy(row.session_type.replace("_", " ").title(), 1310, y + 8, 220, 18)
            copy(row.size_label, 1560, y + 8, 175, 17)
        if not self.rows:
            pill((560, 345, 1200, 440))
            copy("Search or refresh to list saved replays.", 610, 520, 1080, 23)
        copy(f"Page {self.offset // 8 + 1}", 560, 900, 500, 18)
        if self.modal and self.selected is not None:
            popup = delete_popup if self.confirm_delete else rebuild_popup
            popup.draw(surface, self.selected, pill, copy, button)
