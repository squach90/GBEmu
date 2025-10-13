import pygame
import sys
from cpu import CPU
from ppu import PPU

# --- Initialisation ---
cpu = CPU()
ppu = PPU(cpu)
cpu.ppu = ppu

cpu.load_program("../roms/Tetris.gb")
cpu.disable_boot_rom()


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
        # emulation_cycle doit retourner les cycles et appeler ppu.step(cycles)
        cycles = cpu.emulation_cycle()
        if not cycles:
            running = False
            break
        cycles_this_frame += cycles

pygame.quit()
sys.exit()
