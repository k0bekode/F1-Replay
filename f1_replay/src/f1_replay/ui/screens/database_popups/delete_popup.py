"""Customise the delete confirmation here; database actions live in the panel."""
import pygame


# Coordinates use the Settings 1920 x 1080 design canvas.
PANEL_RECT = (690, 355, 740, 380)
CANCEL_RECT = (760, 635, 250, 55)
CONFIRM_RECT = (1100, 635, 250, 55)
TITLE = "DELETE SAVED SESSION?"
DESCRIPTION = "Removes this saved replay and its history."
BACKGROUND = (23, 23, 23)


def draw(surface, session, pill, copy, button):
    shade = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
    shade.fill((0, 0, 0, 180))
    surface.blit(shade, (0, 0))
    pill(PANEL_RECT, BACKGROUND)
    copy(TITLE, 730, 385, 660, 27)
    copy(f"{session.season} / {session.event_name}", 730, 445, 660, 22)
    copy(session.session_type.title(), 730, 484, 660, 20)
    copy(DESCRIPTION, 730, 544, 660, 18)
    copy("Other sessions remain saved.", 730, 576, 660, 18)
    button(CANCEL_RECT, "CANCEL", "cancel")
    button(CONFIRM_RECT, "DELETE", "confirm")
