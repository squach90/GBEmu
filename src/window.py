# Fichier window.py

import pygame
import sys


class GameBoyWindow:
    def __init__(self, cpu, scale=3):
        # Référence à l'instance CPU pour accéder au frameBuffer
        self.cpu = cpu
        self.scale = scale

        # Constantes de l'écran Game Boy
        self.WIDTH = self.cpu.screenWidth
        self.HEIGHT = self.cpu.screenHeight
        
        # Initialisation de Pygame
        pygame.init()
        
        # Création de la fenêtre
        self.screen_width = self.WIDTH * self.scale
        self.screen_height = self.HEIGHT * self.scale
        self.screen = pygame.display.set_mode((self.screen_width, self.screen_height))
        pygame.display.set_caption("GameBoy Emulator - Pygame")

        # Surface pour le rendu des pixels non mis à l'échelle
        # C'est ici que nous allons dessiner les 160x144 pixels du Game Boy
        self.gb_surface = pygame.Surface((self.WIDTH, self.HEIGHT))
        
        # Contrôle du temps pour le framerate
        self.clock = pygame.time.Clock()
        self.FPS = 60 # Le Game Boy tourne à 60 FPS

    def handle_input(self):
        """Gère les événements Pygame (fermeture, touches)"""
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            
            # TODO: Ajouter ici la gestion des touches pour mettre à jour cpu.keys et cpu.ff00
            
    def render_frame(self):
        """Dessine le frameBuffer du CPU sur l'écran Pygame"""
        
        # 1. Dessiner les pixels sur la surface 160x144
        for y in range(self.HEIGHT):
            for x in range(self.WIDTH):
                index = (y * self.WIDTH) + x
                # Le frameBuffer contient le triplet de couleur (R, G, B)
                color = self.cpu.frameBuffer[index] 
                
                # Assurez-vous que l'initialisation du CPU utilise des couleurs (tuples)
                # et non des entiers si vous suivez mon dernier exemple de PPU.
                if isinstance(color, tuple):
                    self.gb_surface.set_at((x, y), color)
                else:
                    # Si frameBuffer est toujours initialisé à 0, utilisez une couleur par défaut
                    self.gb_surface.set_at((x, y), (255, 255, 255)) 

        # 2. Mise à l'échelle et affichage
        # Mise à l'échelle de la surface 160x144 à la taille de la fenêtre (e.g., 480x432)
        scaled_surface = pygame.transform.scale(self.gb_surface, (self.screen_width, self.screen_height))
        
        # Affichage
        self.screen.blit(scaled_surface, (0, 0))
        pygame.display.flip()

        # Limiter le taux de rafraîchissement
        self.clock.tick(self.FPS)

# --- Fin de la classe GameBoyWindow ---