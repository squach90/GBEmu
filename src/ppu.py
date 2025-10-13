import pygame

class PPU:
    SCREEN_WIDTH = 160
    SCREEN_HEIGHT = 144
    VRAM_SIZE = 0x2000
    CYCLES_PER_LINE = 456 

    def __init__(self, cpu):
        self.cpu = cpu
        self.mode_clocks = 0
        self.ly = 0        
        self.lcd_mode = 2  

        self.vram = [0] * self.VRAM_SIZE
        self.frame_buffer = [(255, 255, 255)] * (self.SCREEN_WIDTH * self.SCREEN_HEIGHT)
        # Couleurs Grayscale
        self.colors = [(255, 255, 255), (170, 170, 170), (85, 85, 85), (0, 0, 0)]

        # Pygame setup
        pygame.init()
        self.screen = pygame.display.set_mode((self.SCREEN_WIDTH * 2, self.SCREEN_HEIGHT * 2))
        pygame.display.set_caption("GB Emulator")
        self.clock = pygame.time.Clock()

    # --- PPU Timing et Mode Cycling ---

    def step(self, cycles):
        self.mode_clocks += cycles

        current_mode = self.lcd_mode

        if self.ly < self.SCREEN_HEIGHT: 
            # Lignes visibles (0-143)
            if self.mode_clocks < 80:
                self.lcd_mode = 2  # Mode 2: OAM Scan
            elif self.mode_clocks < (80 + 172): 
                self.lcd_mode = 3  # Mode 3: Drawing
                # Appel critique au dessin. Assurez-vous qu'il n'est appelé qu'une fois par ligne.
                if current_mode != 3: 
                    self.draw_scanline() 
            else:
                self.lcd_mode = 0  # Mode 0: HBlank
                
        else: # Lignes 144 à 153
            self.lcd_mode = 1 # Mode 1: VBlank

        # Mettre à jour STAT (mode bits 0-1)
        stat = self.cpu.read(0xFF41)
        stat = (stat & 0xFC) | self.lcd_mode 
        self.cpu.write(0xFF41, stat) # Utiliser write()

        # Fin de Ligne
        if self.mode_clocks >= self.CYCLES_PER_LINE:
            self.mode_clocks -= self.CYCLES_PER_LINE
            self.ly += 1

            if self.ly == self.SCREEN_HEIGHT: # LY atteint 144
                # Déclencher VBlank et rendre la frame
                self.cpu.memory[0xFF0F] |= 0x01 # Set VBlank interrupt flag
                self.render_frame()
                
            elif self.ly > 153: # LY atteint 154
                self.ly = 0
                self.lcd_mode = 2 # Retour Mode 2

        # Mettre à jour LY Register
        self.cpu.write(0xFF44, self.ly) # Utiliser write() (même si c'est en lecture seule, c'est mieux)


    def render_frame(self):
        """Affiche le framebuffer Pygame sur l'écran."""
        surface = pygame.Surface((self.SCREEN_WIDTH, self.SCREEN_HEIGHT))
        
        # Copie les pixels du framebuffer dans la surface
        for y in range(self.SCREEN_HEIGHT):
            for x in range(self.SCREEN_WIDTH):
                index = y * self.SCREEN_WIDTH + x
                surface.set_at((x, y), self.frame_buffer[index])
        
        # Mise à l'échelle et affichage
        surface = pygame.transform.scale2x(surface)
        self.screen.blit(surface, (0, 0))
        pygame.display.flip()
        self.clock.tick(60)

    # --- BG Drawing Logic ---

    def get_color_from_palette(self, color_index, palette_reg_addr):
        palette = self.cpu.read(palette_reg_addr)
        shift = color_index * 2 
        palette_color_idx = (palette >> shift) & 0x03 
        return self.colors[palette_color_idx]

    def draw_scanline(self):        
        lcdc = self.cpu.read(0xFF40)
        
        # Vérification LCD et BG Enable (Bit 7 et Bit 0)
        if (lcdc & 0x80) == 0: return
        if (lcdc & 0x01) == 0:
            # BG désactivé, remplir avec la couleur blanche par défaut
            bgp = self.cpu.read(0xFF47)
            color_idx_0 = (bgp >> 0) & 0x03 
            final_color = self.colors[color_idx_0]
            start_index = self.ly * self.SCREEN_WIDTH
            end_index = start_index + self.SCREEN_WIDTH
            self.frame_buffer[start_index:end_index] = [final_color] * self.SCREEN_WIDTH
            return

        # Récupération des registres de scroll
        scy = self.cpu.read(0xFF42) 
        scx = self.cpu.read(0xFF43) 
        
        # Configuration des adresses
        tile_map_base = 0x9C00 if (lcdc & 0x08) else 0x9800
        tile_data_8000_method = (lcdc & 0x10)

        # Coordonnées Y
        y_bg = (self.ly + scy) & 0xFF 
        tile_row = y_bg // 8       
        tile_sub_row = y_bg % 8    

        # Dessin des 160 pixels
        for pixel_x in range(self.SCREEN_WIDTH):
            
            # Coordonnées X
            x_bg = (pixel_x + scx) & 0xFF 
            tile_col = x_bg // 8        
            tile_sub_col = x_bg % 8     
            
            # Lecture de l'index de la tuile
            tile_map_addr = tile_map_base + (tile_row * 32) + tile_col
            tile_index = self.cpu.read(tile_map_addr)
            
            # Calcul de l'adresse de la Tile Data
            tile_addr = 0
            if tile_data_8000_method:
                tile_addr = 0x8000 + (tile_index * 16)
            else:
                # Méthode 0x8800 (signed)
                if tile_index < 128:
                    tile_addr = 0x9000 + tile_index * 16
                else:
                    tile_addr = 0x8800 + (tile_index - 128) * 16
            
            # Récupérer les 2 octets pour la ligne dans la tuile
            byte1 = self.cpu.read(tile_addr + (tile_sub_row * 2))     
            byte2 = self.cpu.read(tile_addr + (tile_sub_row * 2) + 1) 
            
            # Décodage du pixel
            bit_pos = 7 - tile_sub_col 
            
            color_index = 0
            color_index |= ((byte2 >> bit_pos) & 1) << 1 
            color_index |= ((byte1 >> bit_pos) & 1) << 0 
            
            # Application de la palette BGP
            final_rgb = self.get_color_from_palette(color_index, 0xFF47) 
            
            # Écriture au Frame Buffer
            buffer_index = (self.ly * self.SCREEN_WIDTH) + pixel_x
            self.frame_buffer[buffer_index] = final_rgb