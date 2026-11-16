"""Shared podium composition for completed sessions and weekend transitions."""
from pathlib import Path

import pygame

from f1_replay.timing.race_timing import format_race_time
from f1_replay.ui.assets import resolve_asset
from f1_replay.ui.replay_theme import FontBook

SIZE = (1600, 900)
TEAMS = [
    ('red bull racing', 'Red Bull RB22.png', 'RED BULL RACING'),
    ('mclaren', 'McLaren MCL40.png', 'McLAREN'),
    ('mercedes', 'Mercedes-AMG F1 W17.png', 'MERCEDES'),
    ('ferrari', 'Ferrari SF-26.png', 'FERRARI'),
    ('aston martin', 'Aston Martin AMR26.png', 'ASTON MARTIN'),
    ('alpine', 'Alpine A526.png', 'ALPINE'),
    ('audi', 'Audi R26.png', 'AUDI'),
    ('cadillac', 'Cadillac MAC-26.png', 'CADILLAC'),
    ('racing bulls', 'Racing Bulls VCARB03.png', 'RACING BULLS'),
    ('williams', 'Williams FW48.png', 'WILLIAMS'),
]
METALS = [(255, 188, 73), (163, 202, 227), (210, 116, 75)]
WHITE, MUTED, RED = (239, 242, 247), (141, 157, 179), (229, 12, 34)


class CompletionScene:
    def __init__(self, frame, next_session=None, fonts=None):
        self.frame = frame
        self.next_session = next_session
        self.transition = next_session is not None
        self.fonts = fonts or FontBook()
        self.images = {}
        self.scaled = {}
        self.buttons = []
        self.pointer = (-1, -1)
        self.pressed = None
        self.focus = None

    def text(self, surface, value, pos, size=20, colour=WHITE, center=False):
        width = 220 if pos[0] == 108 else 260 if center else 265 if pos[0] == 1286 else 850
        while size > 8 and self.fonts.get(size).size(value)[0] > width:
            size -= 1
        if self.fonts.get(size).size(value)[0] > width:
            while value and self.fonts.get(size).size(value + '...')[0] > width:
                value = value[:-1]
            value += '...'
        image = self.fonts.get(size).render(value, True, colour)
        surface.blit(image, image.get_rect(center=pos) if center else pos)

    def image(self, surface, path, box, tint=None):
        if path not in self.images:
            try:
                source = pygame.image.load(str(resolve_asset(path)))
                bounds = source.get_bounding_rect(min_alpha=32)
                if bounds.width and bounds.height:
                    source = source.subsurface(bounds)
                    # Keep decoded asset memory bounded even for large source PNGs.
                    ratio = min(1.0, 900 / max(source.get_size()))
                    self.images[path] = pygame.transform.smoothscale(
                        source, (max(1, round(source.get_width()*ratio)),
                                 max(1, round(source.get_height()*ratio))))
                else:
                    self.images[path] = None
            except (FileNotFoundError, pygame.error):
                self.images[path] = None
        source = self.images[path]
        if source is None:
            return
        ratio = min(box.width/source.get_width(), box.height/source.get_height())
        size = (max(1, int(source.get_width()*ratio)), max(1, int(source.get_height()*ratio)))
        key = (path, size, tint)
        if key not in self.scaled:
            if len(self.scaled) > 120:
                self.scaled.clear()
            self.scaled[key] = pygame.transform.smoothscale(source, size)
            if tint is not None:
                self.scaled[key].fill((*tint, 0), special_flags=pygame.BLEND_RGBA_MAX)
        surface.blit(self.scaled[key], self.scaled[key].get_rect(midbottom=box.midbottom))

    def button(self, surface, label, rect, action, primary=False, icon=None):
        hovered = rect.collidepoint(getattr(self, 'pointer', (-1, -1)))
        pressed = getattr(self, 'pressed', None) == action and hovered
        fill = (189, 12, 31) if pressed and primary else (48, 54, 67) if pressed else (255, 43, 64) if primary and hovered else RED if primary else (37, 44, 58) if hovered else (26, 32, 44)
        pygame.draw.rect(surface, fill, rect, border_radius=5)
        pygame.draw.rect(surface, (255, 86, 99) if primary else (59, 67, 82), rect, 1, border_radius=5)
        if getattr(self, 'focus', None) == len(self.buttons):
            pygame.draw.rect(surface, (137, 192, 255), rect.inflate(6, 6), 2, border_radius=7)
        if icon:
            self.image(surface, Path()/'icons'/icon,
                       pygame.Rect(rect.left+19, rect.centery-12, 24, 24), tint=(255, 255, 255))
            self.text(surface, label.upper(), (rect.centerx+15, rect.centery), 14, center=True)
        else:
            self.text(surface, label.upper(), rect.center, 14, center=True)
        self.buttons.append((rect, action))

    def panel(self, surface, rect, fill=(19, 23, 32), radius=5):
        pygame.draw.rect(surface, fill, rect, border_radius=radius)
        pygame.draw.rect(surface, (49, 55, 69), rect, 1, border_radius=radius)

    def draw(self):
        s = pygame.Surface(SIZE)
        s.fill((0, 0, 0))
        self.buttons = []
        self.image(s, Path()/'Logos/F1-REPLAY-Logo-White.png', pygame.Rect(42, 22, 245, 112))
        self.text(s, self.frame.event_name.upper(), (328, 58), 16, MUTED)
        self.text(s, self.frame.session_name.upper(), (328, 84), 13, MUTED)
        pygame.draw.line(s, (45, 53, 66), (43, 163), (331, 163))
        self.text(s, 'RESULTS', (43, 206), 26)
        for rank, entry in enumerate(self.frame.entries[:3]):
            y = 318+rank*108
            trophy = ('1st.png', '2nd.png', '3rd.png')[rank]
            self.image(s, Path()/'trophy'/trophy, pygame.Rect(43, y+1, 44, 78))
            pygame.draw.line(s, (35, 42, 53), (43, y+94), (329, y+94))
            self.text(s, entry.driver_name.upper(), (108, y+13), 14)
            self.text(s, entry.team_name.upper(), (108, y+43), 12, MUTED)
            self.text(s, self.result_time(rank), (108, y+65), 15, METALS[rank])
        # Draw every portrait before any car, ensuring cars always sit in front.
        centres, tops = [790, 488, 1093], [647, 693, 706]
        for rank in (index for index in (1, 2, 0) if index < len(self.frame.entries)):
            h = (540 if rank == 0 else 430)
            portrait = pygame.Rect(0, 0, int(h*.94), h)
            portrait.midbottom = (centres[rank], tops[rank]+14)
            s.set_clip(pygame.Rect(336, 113, 913, 620))
            art = team_art(self.frame.entries[rank].team_name)
            if art:
                self.image(s, Path('drivers/2026')/art[0]/'mascot.png', portrait)
            s.set_clip(None)
        for rank in (index for index in (1, 2, 0) if index < len(self.frame.entries)):
            x, top = centres[rank], tops[rank]
            width = (396 if rank == 0 else 341)
            car_box = pygame.Rect(0, 0, width, int(width*.57))
            car_box.midbottom = (x, top+14)
            art = team_art(self.frame.entries[rank].team_name)
            if art:
                self.image(s, Path('cars/3d/No Background')/art[1], car_box)
        for rank in (index for index in (1, 2, 0) if index < len(self.frame.entries)):
            x, top = centres[rank], tops[rank]
            # Connected steps share a baseline; no oval plinth or separate cards.
            left, right = [(638, 942), (336, 638), (942, 1249)][rank]
            block = pygame.Rect(left, top+12, right-left, 860-top-12)
            pygame.draw.rect(s, (13, 17, 24), block)
            pygame.draw.rect(s, (60, 61, 68), block, 1)
            pygame.draw.line(s, METALS[rank], block.topleft, block.topright, 3)
            entry = self.frame.entries[rank]
            name, number = entry.driver_name.upper(), entry.driver_number or "—"
            centre = (left+right)//2
            self.text(s, name, (centre, top+45), 16, center=True)
            self.text(s, f'#{number}', (centre, top+77), 25, METALS[rank], True)
            self.text(s, 'BEST LAP' if self.frame.qualifying else 'TOTAL RACE TIME',
                      (centre, top+109), 10, MUTED, True)
            self.text(s, entry.status or format_race_time(entry.full_time_seconds),
                      (centre, top+132), 17, center=True)
        self.panel(s, pygame.Rect(1263, 215, 294, 520), (10, 14, 22), 7)
        self.text(s, 'UP NEXT' if self.transition else 'SESSION COMPLETE', (1286, 245), 12, MUTED)
        target = self.next_session or self.frame
        name = target.event_name.upper()
        suffix = 'GRAND PRIX'
        self.text(s, name.removesuffix(suffix).strip() if name.endswith(suffix) else name, (1286, 297), 25)
        if name.endswith(suffix):
            self.text(s, suffix, (1286, 335), 25)
        self.text(s, target.session_name.upper(), (1286, 391), 13, (255, 96, 104))
        lines = ['Session complete.', 'Continue to the next session', 'or replay this session.'] if self.transition else ['The session is complete.', 'Replay this session', 'or exit to the main menu.']
        for i, line in enumerate(lines):
            self.text(s, line, (1286, 432+26*i), 13, MUTED)
        self.button(s, 'Continue' if self.transition else 'Exit', pygame.Rect(1284, 535, 252, 58), 'primary', True, 'play.png' if self.transition else 'home.png')
        self.button(s, 'Replay session' if self.frame.qualifying else 'Replay race', pygame.Rect(1284, 609, 252, 46), 'replay', icon='replay.png')
        if self.transition:
            self.button(s, 'Main menu', pygame.Rect(1284, 669, 252, 46), 'menu', icon='home.png')
        return s

    def result_time(self, rank):
        entry = self.frame.entries[rank]
        if entry.status:
            return entry.status
        winner = self.frame.entries[0]
        if not self.frame.qualifying and entry.completed_laps < winner.completed_laps:
            laps = winner.completed_laps - entry.completed_laps
            return f'+{laps} LAP' + ('S' if laps != 1 else '')
        if rank and entry.full_time_seconds is not None and winner.full_time_seconds is not None:
            gap = entry.full_time_seconds - winner.full_time_seconds
            if gap >= 0:
                return f'+{gap:.3f}'
        return format_race_time(entry.full_time_seconds)

    @staticmethod
    def layout(size):
        scale = max(0.001, min(size[0]/SIZE[0], size[1]/SIZE[1]))
        dimensions = (max(1, round(SIZE[0]*scale)), max(1, round(SIZE[1]*scale)))
        return dimensions, ((size[0]-dimensions[0])//2, (size[1]-dimensions[1])//2)

    def handle_event(self, event, size):
        dimensions, offset = self.layout(size)
        if hasattr(event, 'pos'):
            self.pointer = ((event.pos[0]-offset[0])*SIZE[0]/dimensions[0], (event.pos[1]-offset[1])*SIZE[1]/dimensions[1])
        if not self.buttons:
            self.draw()
        if event.type in (pygame.WINDOWFOCUSLOST, pygame.VIDEORESIZE):
            self.pressed = None
        if event.type == pygame.KEYDOWN:
            self.pressed = None
            if event.key == pygame.K_TAB:
                step = -1 if getattr(event, 'mod', 0) & pygame.KMOD_SHIFT else 1
                self.focus = ((self.focus + step) if self.focus is not None else (0 if step == 1 else len(self.buttons)-1)) % len(self.buttons)
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                return self.buttons[self.focus or 0][1]
            elif event.key == pygame.K_r:
                return 'replay'
            elif event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
                return 'menu'
        if event.type == pygame.MOUSEMOTION:
            self.focus = None
        if event.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP) and event.button == 1:
            action = next((action for rect, action in self.buttons if rect.collidepoint(self.pointer)), None)
            if event.type == pygame.MOUSEBUTTONDOWN:
                self.pressed = action
            else:
                pressed, self.pressed = self.pressed, None
                if action is not None and action == pressed:
                    return action
        return None

    def render(self, surface):
        dimensions, offset = self.layout(surface.get_size())
        surface.fill((0, 0, 0))
        surface.blit(pygame.transform.smoothscale(self.draw(), dimensions), offset)


def team_art(name):
    """Only known team names may select decorative team artwork."""
    key = name.strip().casefold()
    aliases = {'haas f1 team': 'haas', 'rb': 'racing bulls', 'rb f1 team': 'racing bulls'}
    key = aliases.get(key, key)
    if key == 'haas':
        return ('haas', 'HAAS VF-26.png')
    return next((team[:2] for team in TEAMS if team[0] == key), None)
