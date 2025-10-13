import pygame
import sys
import time
from cpu import CPU
from ppu import PPU

# --- Initialisation ---
cpu = CPU()
ppu = PPU(cpu)
cpu.ppu = ppu

cpu.load_program("../roms/Tetris.gb")
cpu.disable_boot_rom()

# Initialisation de Pygame
pygame.init()
screen = pygame.display.set_mode((160*2, 144*2))
pygame.display.set_caption("GB Emulator")
clock = pygame.time.Clock()

running = True
CYCLES_PER_FRAME = 70224  # 4194304 / 60 FPS

def draw_frame(framebuffer):
    """Dessine le framebuffer PPU sur l'écran"""
    surface = pygame.Surface((160, 144))
    for y in range(144):
        for x in range(160):
            surface.set_at((x, y), framebuffer[y*160 + x])
    surface = pygame.transform.scale2x(surface)
    screen.blit(surface, (0, 0))
    pygame.display.flip()

while running:
    # Gestion des événements Pygame
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

    # Avancer le CPU et le PPU
    cycles_this_frame = 0
    while cycles_this_frame < CYCLES_PER_FRAME:
        cycles = cpu.emulation_cycle()
        cycles_this_frame += cycles

    # À chaque VBlank, dessiner le framebuffer
    if ppu.ly == 144:
        draw_frame(ppu.frame_buffer)

    clock.tick(60)  # Limiter à 60 FPS

pygame.quit()
sys.exit()
