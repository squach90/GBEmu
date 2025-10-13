import pygame

class PPU:
    TILE_SIZE = 8
    SCREEN_WIDTH = 160
    SCREEN_HEIGHT = 144
    VRAM_SIZE = 0x2000

    def __init__(self, cpu):
        self.cpu = cpu
        self.mode_clocks = 0
        self.lcd_mode = 2  # Démarre en Mode 2
        self.ly = 0        # Ligne de balayage actuelle

        # PPU memory (Non utilisé pour le timing, mais conservé pour structure)
        self.vram = [0] * self.VRAM_SIZE

        # Frame buffer (Même pas utilisé pour le rendu blank, mais conservé)
        self.frame_buffer = [(255, 255, 255)] * (self.SCREEN_WIDTH * self.SCREEN_HEIGHT)
        self.colors = [(255, 255, 255), (170, 170, 170), (85, 85, 85), (0, 0, 0)]

        # Pygame screen (Pour l'étape d'affichage VBlank)
        pygame.init()
        self.screen = pygame.display.set_mode((self.SCREEN_WIDTH*2, self.SCREEN_HEIGHT*2))
        pygame.display.set_caption("GB Emulator - Timing Only")
        self.clock = pygame.time.Clock()

    def step(self, cycles):
        self.mode_clocks += cycles


        if self.ly < 144:
            if self.mode_clocks < 80:
                self.lcd_mode = 2  # Mode 2: OAM scan
            elif self.mode_clocks < 252:
                self.lcd_mode = 3  # Mode 3: Drawing (ici, on ne dessine RIEN)
            else:
                self.lcd_mode = 0  # Mode 0: HBlank
        else:
            # Lignes non visibles (144-153)
            self.lcd_mode = 1  # Mode 1: VBlank

        # 2. Fin de Ligne (456 cycles atteints)
        if self.mode_clocks >= 456:
            self.mode_clocks -= 456
            self.ly += 1

            if self.ly == 144:
                
                self.cpu.memory[0xFF0F] |= 0x01
                
                self.render_blank_frame() 
            
            elif self.ly > 153:
                
                self.ly = 0
                self.lcd_mode = 2

        self.cpu.memory[0xFF44] = self.ly


    def render_blank_frame(self):
        # Crée une surface noire
        surface = pygame.Surface((self.SCREEN_WIDTH, self.SCREEN_HEIGHT))
        surface.fill((0, 0, 0)) # Fond noir pour simuler un écran vide
        
        
        surface = pygame.transform.scale2x(surface)
        self.screen.blit(surface, (0, 0))
        pygame.display.flip()
        
        # Synchronisation à 60 FPS
        self.clock.tick(60)
        
    def draw_scanline(self):
        pass