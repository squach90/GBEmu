# Fichier ppu.py

class PPU:
    def __init__(self, cpu):
        self.cpu = cpu
        self.initialize()
    
    def initialize(self):
        self.palette = {
            0: (255, 255, 255),
            1: (52, 104, 86),
            2: (136, 192, 112),
            3: (224, 248, 208)
        }
        self.vram_start = 0x8000
        self.vram_end = 0x97FF
        self.tileSize = 16 

        # État interne du PPU
        self.ly = 0 
        
        # État interne du PPU
        self.lcd_mode = 2  # 0: H-Blank, 1: V-Blank, 2: OAM Search, 3: Pixel Transfer
        self.mode_clocks = 0 # Compteur de cycles dans le mode actuel
        
        # Constantes de temps (en cycles T-State, la Game Boy a un cycle CPU = 4 T-States)
        # Mais dans un émulateur simple, nous utilisons souvent 1 cycle CPU = 1 "cycle".
        # Mode 2: OAM Search (80 T-States / 20 cycles CPU)
        self.OAM_SEARCH_TIME = 80
        # Mode 3: Pixel Transfer (env. 168-290 T-States / 42-72 cycles CPU. Utilisons une moyenne)
        self.PIXEL_TRANSFER_TIME = 172 
        # Mode 0: H-Blank (env. 204-310 T-States / 51-77 cycles CPU)
        self.H_BLANK_TIME = 204
        # Total par ligne (456 T-States / 114 cycles CPU)
        
        # Le temps pour V-Blank (Mode 1) est géré par les lignes 144 à 153.
        self.LINE_CLOCKS = 456
    
    def step(self, cycles):
        # Lire le registre LCDC (LCD Control)
        # L'adresse 0xFF40 contient l'état du LCDC.
        lcdc = self.cpu.read(0xFF40)
        
        # Vérifier si l'affichage est actif (bit 7 de LCDC)
        if not (lcdc & 0x80):
            # L'affichage est désactivé
            # Réinitialiser LY (0xFF44) à 0 et le mode à 0 (H-Blank)
            self.cpu.memory[0xFF44] = 0
            self.mode_clocks = 0
            self.lcd_mode = 0 # Force H-Blank quand l'écran est éteint
            return

        self.mode_clocks += cycles
        
        # Lire la ligne actuelle (LY)
        current_line = self.cpu.read(0xFF44) 
        
        # Logique de la machine à états du PPU
        
        # ------------------ Mode 2: OAM Search (80 cycles) ------------------
        if self.lcd_mode == 2:
            if self.mode_clocks >= self.OAM_SEARCH_TIME:
                self.mode_clocks -= self.OAM_SEARCH_TIME
                self.lcd_mode = 3
                # self.search_oam() # À implémenter : recherche des sprites
                
        # ------------------ Mode 3: Pixel Transfer (env. 172 cycles) ------------------
        elif self.lcd_mode == 3:
            if self.mode_clocks >= self.PIXEL_TRANSFER_TIME:
                self.mode_clocks -= self.PIXEL_TRANSFER_TIME
                self.lcd_mode = 0
                
                # 🔑 Le dessin se fait ici, ligne par ligne
                self.draw_scanline(current_line) 

        # ------------------ Mode 0: H-Blank (204 cycles) ------------------
        elif self.lcd_mode == 0:
            if self.mode_clocks >= self.H_BLANK_TIME:
                self.mode_clocks -= self.H_BLANK_TIME
                
                # Fin de la ligne, passage à la suivante
                current_line += 1
                self.cpu.memory[0xFF44] = current_line # Mise à jour de LY
                
                # Vérifier si on passe en V-Blank
                if current_line >= 144:
                    self.lcd_mode = 1
                    # 📢 V-Blank Interrupt (IF = 0xFF0F, Bit 0)
                    # La Game Boy met le bit 0 à 1 pour demander une interruption
                    self.cpu.memory[0xFF0F] |= 0x01
                    # self.render_frame() # À implémenter : afficher le frameBuffer
                else:
                    # Nouvelle ligne, retour au Mode 2
                    self.lcd_mode = 2

        # ------------------ Mode 1: V-Blank (Lignes 144 à 153) ------------------
        elif self.lcd_mode == 1:
            if self.mode_clocks >= self.LINE_CLOCKS:
                self.mode_clocks -= self.LINE_CLOCKS
                
                # Ligne V-Blank suivante
                current_line += 1
                self.cpu.memory[0xFF44] = current_line
                
                # Fin de V-Blank (retour au début)
                if current_line > 153:
                    self.cpu.memory[0xFF44] = 0 # LY = 0
                    self.lcd_mode = 2
                    # Note: Vous pourriez avoir besoin d'un ajustement fin pour les registres STAT/LYC/Coincidence.

        # 📝 Mise à jour du registre STAT (0xFF41)
        # Les deux bits de poids faible indiquent le mode: 0, 1, 2 ou 3.
        stat = self.cpu.read(0xFF41)
        stat = (stat & 0xFC) | self.lcd_mode # Mettre à jour les bits 0 et 1
        self.cpu.memory[0xFF41] = stat
        # Note: La gestion des interruptions STAT (bits 3-6) doit aussi être implémentée ici.

        # La méthode test() utilise maintenant la référence au CPU
    def draw_scanline(self, line):
        """
        Dessine une ligne de l'arrière-plan/fenêtre dans le frameBuffer.
        """
        lcdc = self.cpu.read(0xFF40)
        
        # 1. Lire les registres de position
        scy = self.cpu.read(0xFF42) # Scroll Y
        scx = self.cpu.read(0xFF43) # Scroll X
        bgp = self.cpu.read(0xFF47) # Palette Background
        
        # Déterminer la base de la carte de tuiles (Tile Map)
        # LCDC bit 3 (BG Tile Map Display Select): 0=0x9800-0x9BFF, 1=0x9C00-0x9FFF
        tile_map_base = 0x9800 if not (lcdc & 0x08) else 0x9C00 

        # Déterminer la base des données de tuiles (Tile Data)
        # LCDC bit 4 (BG & Window Tile Data Select): 0=0x8800-0x97FF, 1=0x8000-0x8FFF
        # Note: 0x8800 utilise un codage signé (-128 à 127) tandis que 0x8000 est non-signé (0 à 255)
        tile_data_base_8000 = (lcdc & 0x10)
        
        # Déterminer quelle ligne du Background Map nous allons dessiner
        y_pos = (line + scy) & 0xFF # Coordonnée Y dans le Background Map (modulo 256)
        tile_row = y_pos // 8       # Numéro de la ligne de tuile (0-31)
        tile_sub_row = y_pos % 8    # Ligne dans la tuile (0-7)

        for pixel_x in range(160):
            # 2. Calculer la position X (Scrolling)
            x_pos = (pixel_x + scx) & 0xFF 
            tile_col = x_pos // 8       # Numéro de la colonne de tuile (0-31)
            tile_sub_col = x_pos % 8    # Colonne dans la tuile (0-7)
            
            # 3. Récupérer l'index de la tuile
            tile_map_addr = tile_map_base + (tile_row * 32) + tile_col
            tile_index = self.cpu.read(tile_map_addr)
            
            # 4. Ajuster l'index pour la base 0x8800
            tile_addr = 0
            if tile_data_base_8000:
                # Base 0x8000 : index 0-255
                tile_addr = 0x8000 + (tile_index * 16)
            else:
                # Base 0x8800 : index -128 à 127 (codage signé)
                if tile_index < 128:
                    tile_addr = 0x9000 + (tile_index * 16)
                else:
                    tile_addr = 0x8800 + ((tile_index - 128) * 16)
            
            # 5. Récupérer les données de la ligne de la tuile (2 octets)
            byte1 = self.cpu.read(tile_addr + (tile_sub_row * 2))
            byte2 = self.cpu.read(tile_addr + (tile_sub_row * 2) + 1)
            
            # 6. Extraire l'indice de couleur (0, 1, 2 ou 3)
            # On utilise le bit correspondant à la position x (7-tile_sub_col)
            bit = 7 - tile_sub_col 
            color_index = 0
            color_index |= ((byte2 >> bit) & 1) << 1 # Bit de poids fort (2^1)
            color_index |= ((byte1 >> bit) & 1) << 0 # Bit de poids faible (2^0)
            
            # 7. Appliquer la palette (BGP)
            # La palette BGP (0xFF47) contient 4 indices de couleur (2 bits chacun)
            palette_shift = color_index * 2
            palette_color_idx = (bgp >> palette_shift) & 0x03
            
            final_color = self.palette[palette_color_idx]
            
            # 8. Écrire dans le Frame Buffer
            # Le frameBuffer est un tableau 1D de taille 160*144
            buffer_index = (line * 160) + pixel_x
            self.cpu.frameBuffer[buffer_index] = final_color

    def test(self):
        # Utilisation de self.cpu.read() pour lire dans la mémoire
        # L'argument pour read() est l'adresse (addr)
        byte_at_vram_start = self.cpu.read(self.vram_start)
        # On pourrait lire quelques octets pour l'exemple
        data_block = [self.cpu.read(addr) for addr in range(self.vram_start, self.vram_start + 8)]
        
        print(f"Octet à l'adresse VRAM 0x{self.vram_start:04X}: 0x{byte_at_vram_start:02X}")
        print(f"Bloc de données (8 octets): {[f'0x{b:02X}' for b in data_block]}")