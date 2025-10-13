import pygame

class PPU:
    TILE_SIZE = 8
    SCREEN_WIDTH = 160
    SCREEN_HEIGHT = 144
    VRAM_SIZE = 0x2000

    def __init__(self, cpu):
        self.cpu = cpu
        self.mode_clocks = 0
        self.lcd_mode = 2
        self.ly = 0

        # PPU memory
        self.vram = [0] * self.VRAM_SIZE

        # Frame buffer (RGB tuples)
        self.frame_buffer = [(255, 255, 255)] * (self.SCREEN_WIDTH * self.SCREEN_HEIGHT)

        # Color palette (simple grayscale)
        self.colors = [(255, 255, 255), (170, 170, 170), (85, 85, 85), (0, 0, 0)]

        # Pygame screen
        pygame.init()
        self.screen = pygame.display.set_mode((self.SCREEN_WIDTH*2, self.SCREEN_HEIGHT*2))
        pygame.display.set_caption("GB Emulator")
        self.clock = pygame.time.Clock()

    def step(self, cycles):
        self.mode_clocks += cycles

        # Déterminer le mode
        if self.ly < 144:
            for x in range(160):
                color_index = (x // 40) % 4  # 4 couleurs
                color = [(255,255,255), (170,170,170), (85,85,85), (0,0,0)][color_index]
                self.frame_buffer[self.ly*160 + x] = color
            if self.mode_clocks < 80:
                self.lcd_mode = 2  # OAM scan
            elif self.mode_clocks < 252:
                self.lcd_mode = 3  # Drawing
                self.draw_scanline()
            else:
                self.lcd_mode = 0  # HBlank
        else:
            self.lcd_mode = 1  # VBlank

        # Fin de ligne
        if self.mode_clocks >= 456:
            self.mode_clocks -= 456
            self.ly += 1

            if self.ly == 144:
                # Début VBlank
                self.cpu.memory[0xFF0F] |= 0x01
                self.render_frame()
            elif self.ly > 153:
                self.ly = 0
                self.lcd_mode = 2

        # Écrire LY dans la mémoire
        self.cpu.memory[0xFF44] = self.ly

    def draw_scanline(self):
        """
        Dessine la ligne LY du background dans le frame buffer.
        Pour l'instant, on utilise des tiles aléatoires pour test.
        """
        # Tile map de fond à 0x9800 (juste un exemple)
        tile_map_addr = 0x1800  # VRAM offset pour simplifier

        for x in range(self.SCREEN_WIDTH):
            tile_index = self.vram[(tile_map_addr + (x//8)) % self.VRAM_SIZE]
            color_id = tile_index % 4
            self.frame_buffer[self.ly * self.SCREEN_WIDTH + x] = self.colors[color_id]

    def render_frame(self):
        """Affiche le frame buffer dans la fenêtre pygame"""
        surface = pygame.Surface((self.SCREEN_WIDTH, self.SCREEN_HEIGHT))
        for y in range(self.SCREEN_HEIGHT):
            for x in range(self.SCREEN_WIDTH):
                surface.set_at((x, y), self.frame_buffer[y*self.SCREEN_WIDTH + x])
        surface = pygame.transform.scale2x(surface)
        self.screen.blit(surface, (0, 0))
        pygame.display.flip()
        self.clock.tick(60)
