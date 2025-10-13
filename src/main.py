import pygame
import sys
# Assurez-vous que les classes CPU et PPU sont accessibles (soit importées, soit dans ce fichier)
from cpu import CPU 
# from ppu import PPU 

# --- Initialisation ---
cpu = CPU()
# ppu = PPU(cpu)
# cpu.ppu = ppu

# 🔑 NOTE: Assurez-vous que le chemin vers votre ROM est correct
cpu.load_program("../roms/Tetris.gb")


running = True
CYCLES_PER_FRAME = 70224  # 4194304 / 60 FPS

while running:
    # Gestion des événements Pygame
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

    # Avancer le CPU pour un cadre complet
    cycles_this_frame = 0
    while cycles_this_frame < CYCLES_PER_FRAME:
        # emulation_cycle appelle ppu.step()
        cycles = cpu.emulation_cycle()
        
        # Si emulation_cycle retourne 0 (opcode inconnu ou erreur), on arrête.
        if cycles == 0:
            running = False
            break
            
        cycles_this_frame += cycles

pygame.quit()
sys.exit()