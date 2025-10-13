import pygame
import sys
import time 

class CPU:
    def __init__(self, ppu=None):
        self.initialize()
        self.ppu = ppu

    def initialize(self):
        # 64Kb
        self.memory = [0] * 0x10000

        # Registers
        self.A = 0
        self.F = 0
        self.B = 0
        self.C = 0
        self.D = 0
        self.E = 0
        self.H = 0
        self.L = 0

        self.SP = 0xFFFE         # Stack Pointer
        self.PC = 0x0000         # Boot ROM starts here

        # Screen
        self.screenWidth = 160
        self.screenHeight = 144
        # 🔧 FIX: Initialiser avec des tuples RGB au lieu de 0
        self.frameBuffer = [(255, 255, 255)] * (self.screenHeight * self.screenWidth)

        # Timer Registers
        self.timeDIV = 0
        self.timeTIMA = 0
        self.timeTMA = 0
        self.timeTAC = 0

        self.IME = 1
        self.enable_ime_after_next = False

        self.CPU_Frequency = 4194304.0
        self.T_STATE_DURATION = 1.0 / self.CPU_Frequency

        # Joypad
        self.keys = {
            "A": 1, "B": 1, "START": 1, "SELECT": 1,
            "UP": 1, "DOWN": 1, "LEFT": 1, "RIGHT": 1
        }
        self.ff00 = 0b11111111

        # Load BIOS
        with open("gb_bios.bin", "rb") as f:
            self.boot_rom = list(f.read())

        self.boot_rom_enabled = True

    def load_program(self, filename):
        with open(filename, "rb") as f:
            program = f.read()
        for i, b in enumerate(program):
            self.memory[i] = b

    def read(self, addr):
        if self.boot_rom_enabled and addr < 0x100:
            return self.boot_rom[addr]
        return self.memory[addr]
    
    def write(self, addr, value):
        value &= 0xFF
        
        # 0x8000 - 0x9FFF: VRAM
        if 0x8000 <= addr <= 0x9FFF:
            self.memory[addr] = value
        
        # 0xFE00 - 0xFE9F: OAM
        elif 0xFE00 <= addr <= 0xFE9F:
            self.memory[addr] = value
            
        # 0xFF00 - 0xFF7F: I/O Registers (LCDC, LY, etc.)
        elif 0xFF00 <= addr <= 0xFF7F:
            if addr == 0xFF44: # LY is read-only
                pass
            else:
                self.memory[addr] = value
                
        else:
            # Pour la ROM et la WRAM, on écrit directement dans self.memory (simplifié)
            self.memory[addr] = value

    def disable_boot_rom(self):
        self.boot_rom_enabled = False

    def execute_cb_instruction(self, cb_opcode):
    
        # 0x40 - 0x7F : Instructions BIT (Tester un bit)
        if 0x40 <= cb_opcode <= 0x7F:
            
            # Le format est BIT b, r/ (HL)
            bit_index = (cb_opcode >> 3) & 0x07 # b = bit (0 à 7)
            register_code = cb_opcode & 0x07      # r = registre (0 à 7, où 6 = (HL))
            
            target_value = 0
            
            # 0 à 5, 7 = Registres B, C, D, E, H, L, A
            if register_code == 0x00: target_value = self.B
            elif register_code == 0x01: target_value = self.C
            elif register_code == 0x02: target_value = self.D
            elif register_code == 0x03: target_value = self.E
            elif register_code == 0x04: target_value = self.H
            elif register_code == 0x05: target_value = self.L
            elif register_code == 0x07: target_value = self.A
                
            # 6 = (HL) (lecture de la mémoire)
            elif register_code == 0x06:
                HL = (self.H << 8) | self.L
                target_value = self.read(HL)
                
            # Tester le bit
            bit_test = (target_value >> bit_index) & 1
            
            # Mettre à jour les drapeaux
            self.F &= 0x10 # Réinitialiser Z, N, H. (Laisser C intact)
            if bit_test == 0:
                self.F |= 0x80 # Z = 1 (Résultat = 0)
            self.F |= 0x20 # H = 1 (Half Carry)
            # N = 0 (Flag de soustraction)
            
            # Coût en cycles
            if register_code == 0x06:
                self.cycles_spent = 16
            else:
                self.cycles_spent = 8
    
    def emulation_cycle(self):
        # Fetch
        opcode = self.read(self.PC)
        self.PC = (self.PC + 1) & 0xFFFF
        cycles_spent = 4

        # Decode and Execute

        match (opcode):
            case (0x00):
                # NOP
                pass
            
            case (0x01):
                low = self.read(self.PC)       # C
                high = self.read(self.PC + 1)  # B
                self.C = low
                self.B = high
                self.PC = (self.PC + 2) & 0xFFFF 
                print(f"LD BC, d16 → BC={self.B:02X}{self.C:02X} (B=0x{self.B:02X}, C=0x{self.C:02X})")

                    
            case (0x02):
                addr = (self.B << 8) | self.C
                self.memory[addr] = self.A
                print(f"LD (BC), A → adresse=0x{addr:04X}, A=0x{self.A:02X}")

            case (0x03):
                BC = (self.B << 8) | self.C
                BC += 1
                self.B = (BC >> 8) & 0xFF
                self.C = BC & 0xFF
                print(f"INC BC → BC=0x{BC:04X}")

            case (0x05):
                self.B -= 1
                self.B &= 0xFF
                print(f"DEC B → B=0x{self.B:02X}")
            
            case (0x06):
                self.B = self.read(self.PC)
                self.PC = (self.PC + 1) & 0xFFFF
                print(f"LD B, d8 → B=0x{self.B:02X}")
            
            case (0x07):
                carry = (self.A >> 7) & 1  # sauvegarde du bit 7
                self.A = ((self.A << 1) & 0xFF) | carry  # rotation circulaire
                # Met à jour les flags
                self.F = 0  # reset tous
                if carry:
                    self.F |= 0x10  # C = 1
                print(f"RLCA → A=0x{self.A:02X}, C={carry}")
            
            case (0x09):
                HL = (self.H << 8) | self.L
                BC = (self.B << 8) | self.C
                result = HL + BC

                self.F = (self.F & 0x80)
                
                if ((HL & 0x0FFF) + (BC & 0x0FFF)) > 0x0FFF:
                    self.F |= 0x20  # H = 1
                if result > 0xFFFF:
                    self.F |= 0x10  # C = 1

                HL = result & 0xFFFF
                self.H = (HL >> 8) & 0xFF
                self.L = HL & 0xFF

                print(f"ADD HL, BC → HL=0x{HL:04X}, F=0x{self.F:02X}")

            
            case (0x0B):
                BC = ((self.B << 8) | self.C) - 1
                BC &= 0xFFFF  # garde la valeur sur 16 bits
                self.B = (BC >> 8) & 0xFF
                self.C = BC & 0xFF
                print(f"DEC BC → BC=0x{BC:04X}")


            case (0x0C):
                self.C += 1
                self.C &= 0xFF
                print(f"INC C → C=0x{self.C:02X}")

            case (0x0D):
                self.C -= 1
                self.C &= 0xFF
                print(f"DEC C → C=0x{self.C:02X}")

            
            case (0x0E):
                self.C = self.read(self.PC)
                self.PC = (self.PC + 1) & 0xFFFF
                print(f"LD C, d8 → C=0x{self.C:02X}")

            case (0x11):
                low = self.read(self.PC)
                high = self.read(self.PC + 1)

                self.E = low
                self.D = high
                self.PC = (self.PC + 2) & 0xFFFF

                print(f"LD DE, d16 → DE={self.D:02X}{self.E:02X} (D={self.D:02X}, E={self.E:02X})")

            case (0x12):
                addr = (self.D << 8) | self.E 
                self.memory[addr] = self.A
                print(f"LD (DE), A → addr=0x{addr:04X}, A=0x{self.A:02X}")
            
            case (0x14):
                self.D = (self.D + 1) & 0xFF  # stay on 8 bits
                # Update of flags
                self.F &= 0x10  # keep only H flag
                if self.D == 0:
                    self.F |= 0x80  # Z = 1
                else:
                    self.F &= 0x7F  # Z = 0
                self.F &= 0xEF      # N = 0
                print(f"INC D → D=0x{self.D:02X}")
            
            case (0x17):
                old_bit_7 = (self.A >> 7) & 1
                old_C = (self.F >> 4) & 1
                                
                self.A = (self.A << 1) | old_C
                self.A &= 0xFF                                 
                self.F = 0
                if old_bit_7 == 1:
                    self.F |= 0x10
                    
                print(f"RLA → A=0x{self.A:02X}, Flags=0x{self.F:02X}")
                cycles_spent = 4 
            
            case (0x18):
                offset = self.read(self.PC)
                self.PC = (self.PC + 1) & 0xFFFF
                if offset >= 0x80:
                    offset -= 0x100
                self.PC = (self.PC + offset) & 0xFFFF
                print(f"JR {offset:+} → PC=0x{self.PC:04X}")
            
            case (0x1A):
                addr = (self.D << 8) | self.E
                self.A = self.read(addr)
                print(f"LD A, (DE) → A=0x{self.A:02X}, addr=0x{addr:04X}")
                cycles_spent = 8
            
            case (0x1C):
                self.E = (self.E + 1) & 0xFF  # stay on 8 bits
                # Update of flags
                self.F &= 0x10  # keep only H flag
                if self.E == 0:
                    self.F |= 0x80  # Z = 1
                else:
                    self.F &= 0x7F  # Z = 0
                self.F &= 0xEF      # N = 0
                print(f"INC E → E=0x{self.E:02X}")

            
            case (0x20):
                if (self.F & 0x80) == 0:
                    offset = self.read(self.PC)
                    self.PC = (self.PC + 1) & 0xFFFF
                    if offset >= 0x80:
                        offset_signed = offset - 0x100
                    else:
                        offset_signed = offset
                    if (self.F & 0x80) == 0:
                        self.PC = (self.PC + offset_signed) & 0xFFFF
                    print(f"JR NZ, {offset_signed:+} → PC=0x{self.PC:04X}")
                else:
                    self.PC = (self.PC + 1) & 0xFFFF
            
            case (0x21):
                low = self.read(self.PC)
                high = self.read(self.PC + 1)
                self.H = high
                self.L = low
                self.PC = (self.PC + 2) & 0xFFFF
                if self.PC + 1 >= 0x10000:
                    raise Exception(f"PC out of range for LD HL, d16: 0x{self.PC:04X}")

                print(f"LD HL, d16 → HL = {self.H:02X}{self.L:02X} (H={self.H:02X}, L={self.L:02X})")
            
            case (0x23):
                HL = (self.H << 8) | self.L
                HL += 1
                self.H = (HL >> 8) & 0xFF
                self.L = HL & 0xFF
                print(f"INC HL → HL=0x{HL:04X}")
            
            case (0x24):
                self.H = (self.H + 1) & 0xFF  # stay on 8 bits
                # Update of flags
                self.F &= 0x10  # keep only H flag
                if self.H == 0:
                    self.F |= 0x80  # Z = 1
                else:
                    self.F &= 0x7F  # Z = 0
                self.F &= 0xEF      # N = 0
                print(f"INC H → H=0x{self.H:02X}")
            
            case (0x28):
                offset = self.read(self.PC)
                self.PC = (self.PC + 1) & 0xFFFF
                if (self.F & 0x80) != 0:  # if Z == 1
                    if offset >= 0x80:
                        offset -= 0x100
                    self.PC = (self.PC + offset) & 0xFFFF
                print(f"JR Z, {offset:+} → PC=0x{self.PC:04X}")

            
            case (0x2A):
                addr = (self.H << 8) | self.L 
                self.A = self.memory[addr]    
                addr = (addr + 1) & 0xFFFF    
                self.H = (addr >> 8) & 0xFF   
                self.L = addr & 0xFF          
                print(f"LD A, (HL+) → A=0x{self.A:02X}, HL=0x{addr:04X}")
            
            case (0x2C):
                self.L = (self.L + 1) & 0xFF  # stay on 8 bits
                # Update of flags
                self.F &= 0x10  # keep only H flag
                if self.L == 0:
                    self.F |= 0x80  # Z = 1
                else:
                    self.F &= 0x7F  # Z = 0
                self.F &= 0xEF      # N = 0
                print(f"INC L → L=0x{self.L:02X}")
            
            case (0x31):
                low = self.read(self.PC + 1)
                high = self.read(self.PC + 2)
                self.SP = (high << 8) | low
                self.PC = (self.PC + 3) & 0xFFFF
                print(f"LD SP, d16 → SP=0x{self.SP:04X}")


            case (0x32):
                HL = (self.H << 8) | self.L
                self.memory[HL] = self.A
                HL = (HL - 1) & 0xFFFF
                self.H = HL >> 8
                self.L = HL & 0xFF
                print(f"LD (HL-), A → HL=0x{HL:02X}")
            
            case (0x36):
                HL = (self.H << 8) | self.L
                self.memory[HL] = self.read(self.PC)
                self.PC = (self.PC + 1) & 0xFFFF
                print(f"LD (HL), d8 → HL=0x{HL:04X}")
            
            case (0x37):
                self.F = (self.F & 0x80) | 0x10
                print(f"SCF → F=0x{self.F:02X}")

            
            case (0x39):
                HL = (self.H << 8) | self.L
                result = HL + self.SP
                self.F &= 0x3F  # Clear N, H, C
                if ((HL & 0xFFF) + (self.SP & 0xFFF)) > 0xFFF:
                    self.F |= 0x20  # H = 1
                if result > 0xFFFF:
                    self.F |= 0x10  # C = 1
                HL = result & 0xFFFF
                self.H = (HL >> 8) & 0xFF
                self.L = HL & 0xFF
                print(f"ADD HL, SP → HL=0x{HL:04X}")
            
            case (0x3C):
                self.A = (self.A + 1) & 0xFF  # stay on 8 bits
                # Update of flags
                self.F &= 0x10  # keep only H flag
                if self.A == 0:
                    self.F |= 0x80  # Z = 1
                else:
                    self.F &= 0x7F  # Z = 0
                self.F &= 0xEF      # N = 0
                print(f"INC A → A=0x{self.A:02X}")
            
            case (0x3E):
                self.A = self.read(self.PC)
                self.PC = (self.PC + 1) & 0xFFFF
                print(f"LD A, d8 → A=0x{self.A:02X}")
            
            case (0x47):
                self.B = self.A
                print(f"LD B, A → B=0x{self.B:02X}")
            
            case (0x4F):
                self.C = self.A
                print(f"LD C, A → C=0x{self.C:02X}")

            case (0x69):
                self.L = self.C
                print(f"LD L, C → L=0x{self.L:02X}")
            
            case (0x77):
                addr = (self.H << 8) | self.L
                self.memory[addr] = self.A
                print(f"LD (HL), A → memory[0x{addr:04X}] = 0x{self.A:02X}")

            
            case (0x78):
                self.A = self.B
                print(f"LD A, B → A=0x{self.A:02X}")
            
            case (0x7C):
                self.A = self.H
                print(f"LD A, H → A=0x{self.A:02X}")

            case (0x7D):
                self.A = self.L
                print(f"LD A, L → A=0x{self.A:02X}")


            case (0xA1):
                self.A &= self.C
                self.F = 0b00100000  # H=1, N=0, C=0, Z
                if self.A == 0:
                    self.F |= 0x80  # Z flag
                print(f"AND A, C → A=0x{self.A:02X}, F=0x{self.F:02X}")
            
            case (0xA7):
                self.A &= self.A
                self.F = 0b00100000  # H=1, N=0, C=0
                if self.A == 0:
                    self.F |= 0x80  # Z = 1
                print(f"AND A → A=0x{self.A:02X}, F=0x{self.F:02X}")


            case (0xAF):
                self.A ^= self.A
                self.F = 0b10000000  # Z=1, N=0, H=0, C=0
                print(f"XOR A, A → A={self.A:04X}")
            
            case (0xB1):
                self.A |= self.C  # OR A, C
                # Flags Updates
                self.F = 0        # Flags Reset
                if self.A == 0:
                    self.F |= 0x80  # Z = 1 if result = 0
                print(f"OR C → A=0x{self.A:02X}, F=0x{self.F:02X}")
            
            case (0xC0):
                if (self.F & 0x80) == 0:  # Z flag = 0 ?
                    low = self.memory[self.SP]
                    self.SP = (self.SP + 1) & 0xFFFF
                    high = self.memory[self.SP]
                    self.SP = (self.SP + 1) & 0xFFFF
                    self.PC = (high << 8) | low
                    print(f"RET NZ → PC=0x{self.PC:04X}, SP=0x{self.SP:04X}")
                else:
                    print("RET NZ → condition not met")

            case (0xC1):
                if self.SP < 0 or self.SP + 1 >= 0x10000:
                    raise Exception(f"SP out of range: 0x{self.SP:04X}")

                self.C = self.memory[self.SP]
                self.SP = (self.SP + 1) & 0xFFFF
                self.B = self.memory[self.SP]
                self.SP = (self.SP + 1) & 0xFFFF
                print(f"POP BC → BC=0x{self.B:02X}{self.C:02X}, SP=0x{self.SP:04X}")

            
            case (0xC3):
                low = self.read(self.PC)
                high = self.read(self.PC + 1)
                self.PC = (self.PC + 2) & 0xFFFF
                self.PC = (high << 8) | low
                
                print(f"JP {hex(self.PC)}")
            
            case (0xC4):
                if self.F & 0x80 == 0:  # Z flag = 0 → NZ
                    low = self.read(self.PC)
                    high = self.read(self.PC + 1)
                    addr = (high << 8) | low
                    self.PC = (self.PC + 2) & 0xFFFF

                    self.SP -= 1
                    self.memory[self.SP] = (self.PC >> 8)      # high byte
                    self.SP -= 1
                    self.memory[self.SP] = (self.PC & 0xFF)    # low byte

                    
                    self.PC = addr
                else:
                    self.PC = (self.PC + 2) & 0xFFFF

                            
            case (0xC5):
                self.SP = (self.SP - 1) & 0xFFFF
                self.memory[self.SP] = self.B  # High byte
                self.SP = (self.SP - 1) & 0xFFFF
                self.memory[self.SP] = self.C  # Low byte
                print(f"PUSH BC → SP=0x{self.SP:04X}, B=0x{self.B:02X}, C=0x{self.C:02X}")
            
            case (0xC8):  # RET Z
                if (self.F & 0x80) != 0:  # Z flag = 1 ?
                    low = self.read(self.SP)
                    self.SP = (self.SP + 1) & 0xFFFF
                    high = self.read(self.SP)
                    self.SP = (self.SP + 1) & 0xFFFF
                    self.PC = (high << 8) | low
                    print(f"RET Z → PC=0x{self.PC:04X}, SP=0x{self.SP:04X}")
                else:
                    print("RET Z → condition false, no jump")

          
            case (0xC9):  # RET
                if self.SP < 0 or self.SP + 1 >= 0x10000:
                    raise Exception(f"SP out of range: 0x{self.SP:04X}")

                low_byte = self.memory[self.SP]
                self.SP = (self.SP + 1) & 0xFFFF
                high_byte = self.memory[self.SP]
                self.SP = (self.SP + 1) & 0xFFFF

                self.PC = ((high_byte << 8) | low_byte) & 0xFFFF
                print(f"RET → PC=0x{self.PC:04X}, SP=0x{self.SP:04X}")
            
            case (0xCB):
                cb_opcode = self.read(self.PC)
                self.PC = (self.PC + 1) & 0xFFFF
                cycles_spent = 8 # La plupart des instructions CB prennent au moins 8 cycles

                # Exécuter l'instruction CB
                self.execute_cb_instruction(cb_opcode)

            case (0xCD):
                low = self.read(self.PC)
                high = self.read(self.PC + 1)
                addr = (high << 8) | low
                self.PC = (self.PC + 2) & 0xFFFF

                self.SP = (self.SP - 1) & 0xFFFF
                self.memory[self.SP] = (self.PC >> 8) & 0xFF  # High
                self.SP = (self.SP - 1) & 0xFFFF
                self.memory[self.SP] = self.PC & 0xFF         # Low

                self.PC = addr & 0xFFFF
                print(f"CALL 0x{addr:04X} → SP=0x{self.SP:04X}")
            
            case (0xD5):
                self.SP = (self.SP - 1) & 0xFFFF
                self.memory[self.SP] = self.D  # High byte
                self.SP = (self.SP - 1) & 0xFFFF
                self.memory[self.SP] = self.E  # Low byte
                print(f"PUSH DE → SP=0x{self.SP:04X}, D=0x{self.D:02X}, E=0x{self.E:02X}")


                            
            case (0xD8):
                if (self.F & 0x10) != 0:  # C flag = 1 ?
                    low = self.read(self.SP)
                    self.SP += 1
                    high = self.read(self.SP)
                    self.SP += 1
                    self.PC = (high << 8) | low
                    print(f"RET C → PC=0x{self.PC:04X}")
                else:
                    print("RET C → condition false, no jump")

            case (0xE0):
                a8 = self.read(self.PC)
                addr = 0xFF00 + a8
                self.memory[addr] = self.A
                self.PC = (self.PC + 1) & 0xFFFF
                print(f"LD (0x{addr:04X}), A → memory=0x{self.A:02X}")
            
            case (0xE1):
                self.L = self.memory[self.SP]
                self.SP += 1
                self.H = self.memory[self.SP]
                self.SP += 1
                print(f"POP HL → HL=0x{self.H:02X}{self.L:02X}, SP=0x{self.SP:04X}")
            
            case (0xE2):
                addr = 0xFF00 + self.C
                self.memory[addr] = self.A
                print(f"LD (0xFF00 + C), A → memory[0x{addr:04X}] = 0x{self.A:02X}")
            
            case (0xE5):
                self.SP -= 1
                self.memory[self.SP] = self.H
                self.SP -= 1
                self.memory[self.SP] = self.L
                print(f"PUSH HL → SP=0x{self.SP:04X}, H=0x{self.H:02X}, L=0x{self.L:02X}")
            
            case (0xE6):
                d8 = self.read(self.PC) # Read the next octets
                self.PC = (self.PC + 1) & 0xFFFF
                self.A &= d8              # A = A AND d8

                self.F = 0b00100000       # H=1, N=0, C=0
                if self.A == 0:
                    self.F |= 0x80        # Z=1 si A=0

                print(f"AND A, d8 → A=0x{self.A:02X}, F=0x{self.F:02X}")

            case (0xEA):
                low = self.read(self.PC)
                high = self.read(self.PC + 1)
                addr = (high << 8) | low
                self.PC = (self.PC + 2) & 0xFFFF
                self.memory[addr] = self.A
                print(f"LD (0x{addr:04X}), A → memory[0x{addr:04X}] = 0x{self.A:02X}")



            case (0xF0):
                a8 = self.read(self.PC)
                self.PC = (self.PC + 1) & 0xFFFF
                addr = 0xFF00 + a8
                self.A = self.memory[addr]
                print(f"LD A, (0x{addr:04X}) → A=0x{self.A:02X}")
            
            case (0xF1):
                self.F = self.memory[self.SP]
                self.SP += 1
                self.A = self.memory[self.SP]
                self.SP += 1
                print(f"POP AF → AF=0x{self.A:02X}{self.F:02X}, SP=0x{self.SP:04X}")

            case (0xF3):
                self.IME = 0
                print("DI → Interrupts disabled")
            
            case (0xF5):
                self.SP -= 1
                self.memory[self.SP] = self.A
                self.SP -= 1
                self.memory[self.SP] = self.F
                print(f"PUSH AF → SP=0x{self.SP:04X}, A=0x{self.A:02X}, F=0x{self.F:02X}")
            
            case (0xFA):
                low = self.read(self.PC)
                high = self.read(self.PC + 1)
                addr = (high << 8) | low
                self.PC = (self.PC + 2) & 0xFFFF
                self.A = self.memory[addr]
                print(f"LD A, (0x{addr:04X}) → A=0x{self.A:02X}")
            
            case (0xFB):
                self.enable_ime_after_next = True
                print("EI → IME will be enabled after next instruction")

                            
            case (0xFE):
                d8 = self.read(self.PC)
                self.PC = (self.PC + 1) & 0xFFFF
                result = self.A - d8
                
                if result & 0xFF == 0:
                    self.F |= 0x80        # Z = 1
                else:
                    self.F &= 0x7F        # Z = 0

                self.F |= 0x40            # N=1
                if (self.A & 0xF) < (d8 & 0xF):
                    self.F |= 0x20        # H=1
                else:
                    self.F &= 0xDF        # H=0
                if self.A < d8:
                    self.F |= 0x10        # C=1
                else:
                    self.F &= 0xEF        # C=0
                print(f"CP d8 → A=0x{self.A:02X}, d8=0x{d8:02X}, F=0x{self.F:02X}")



            case (0xFF):
                PC_high = (self.PC >> 8) 
                PC_low = (self.PC & 0xFF)
                self.SP -= 1
                self.memory[self.SP] = PC_high
                self.SP -= 1
                self.memory[self.SP] = PC_low
                self.PC = 0x0038 & 0xFFFF
                print(f"RST 7 → PC pushed: {PC_high:02X}{PC_low:02X}, SP={self.SP:04X}, PC=0x{self.PC:04X}")


            case (_):
                print(f"Unknown opcode: 0x{opcode:X}")
                return False
        
        if self.ppu: # S'assurer que le PPU est initialisé
            self.ppu.step(cycles_spent)
        
        time_to_sleep = cycles_spent * self.T_STATE_DURATION

        if self.enable_ime_after_next:
            self.IME = 1
            self.enable_ime_after_next = False
            # debug
            print("IME enabled (EI effect applied)")

        if self.IME:
            IF = self.memory[0xFF0F]
            IE = self.memory[0xFFFF]
            pending = IF & IE
            if pending:
                for i in range(5):
                    mask = 1 << i
                    if pending & mask:
                        self.memory[0xFF0F] = IF & (~mask) & 0xFF
                        self.SP = (self.SP - 1) & 0xFFFF
                        self.memory[self.SP] = (self.PC >> 8) & 0xFF  # high
                        self.SP = (self.SP - 1) & 0xFFFF
                        self.memory[self.SP] = self.PC & 0xFF         # low
                        self.IME = 0
                        self.PC = 0x40 + (i * 8)
                        print(f"Interrupt {i} serviced → vector=0x{self.PC:04X}, SP=0x{self.SP:04X}")
                        break

        return cycles_spent


# # --- Test/Main ---
# from ppu import PPU
# from window import GameBoyWindow


# cpu = CPU()
# ppu = PPU(cpu)
# cpu.ppu = ppu

# cpu.load_program("../roms/Tetris.gb")
# cpu.disable_boot_rom()

# running = True
# CYCLES_PER_FRAME = 70224

# while running:
#     cycles_this_frame = 0
#     while cycles_this_frame < CYCLES_PER_FRAME:
#         cycles = cpu.emulation_cycle()
#         cycles_this_frame += cycles
#         time.sleep(0.001)  # import time
#         ppu.step(cycles)
#         value = cpu.memory[0xFF40]
#         print("LCDC:", hex(value))

#     # Ici tu pourrais appeler une fonction d’affichage
#     # ex : draw_frame(ppu.framebuffer)
