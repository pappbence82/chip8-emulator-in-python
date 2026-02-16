import pygame
import sys
import os
import random


class Emulator:
    def __init__(self, rom_path: str):
        # Config
        self.rom_path = rom_path

        self.SCALE = 10
        self.WIDTH = 64
        self.HEIGHT = 32

        self.WINDOW_WIDTH = self.WIDTH * self.SCALE
        self.WINDOW_HEIGHT = self.HEIGHT * self.SCALE

        self.FPS = 60
        self.CPU_HZ = 600

        self.window_name = os.path.splitext(
            os.path.basename(rom_path)
        )[0]

        # Memory (4KB)
        self.memory = [0] * 4096

        # Registers V0-VF
        self.V = [0] * 16

        # Index register
        self.I = 0

        # Program counter
        self.pc = 0x200

        # Stack
        self.stack = []
        self.sp = 0

        # Timers
        self.delay_timer = 0
        self.sound_timer = 0

        # Display (64x32)
        self.display = [0] * (64 * 32)

        # Keypad
        self.keys = [0] * 16

        # Draw flag
        self.draw_flag = False

        # Fonts

        self.fontset = [
            0xF0, 0x90, 0x90, 0x90, 0xF0,  # 0
            0x20, 0x60, 0x20, 0x20, 0x70,  # 1
            0xF0, 0x10, 0xF0, 0x80, 0xF0,  # 2
            0xF0, 0x10, 0xF0, 0x10, 0xF0,  # 3
            0x90, 0x90, 0xF0, 0x10, 0x10,  # 4
            0xF0, 0x80, 0xF0, 0x10, 0xF0,  # 5
            0xF0, 0x80, 0xF0, 0x90, 0xF0,  # 6
            0xF0, 0x10, 0x20, 0x40, 0x40,  # 7
            0xF0, 0x90, 0xF0, 0x90, 0xF0,  # 8
            0xF0, 0x90, 0xF0, 0x10, 0xF0,  # 9
            0xF0, 0x90, 0xF0, 0x90, 0x90,  # A
            0xE0, 0x90, 0xE0, 0x90, 0xE0,  # B
            0xF0, 0x80, 0x80, 0x80, 0xF0,  # C
            0xE0, 0x90, 0x90, 0x90, 0xE0,  # D
            0xF0, 0x80, 0xF0, 0x80, 0xF0,  # E
            0xF0, 0x80, 0xF0, 0x80, 0x80   # F
        ]

        for i in range(len(self.fontset)):
            self.memory[0x50 + i] = self.fontset[i]

        # Pygame
        pygame.init()

        self.screen = pygame.display.set_mode(
            (self.WINDOW_WIDTH, self.WINDOW_HEIGHT)
        )

        pygame.display.set_caption(self.window_name)

        self.clock = pygame.time.Clock()

        self.load_rom()

    def load_rom(self):
        with open(self.rom_path, "rb") as f:
            data = f.read()

        for i in range(len(data)):
            self.memory[0x200 + i] = data[i]


    def cycle(self):
        # Fetch
        opcode = (
            self.memory[self.pc] << 8 |
            self.memory[self.pc + 1]
        )

        self.pc += 2

        # Decode
        nnn = opcode & 0x0FFF
        nn = opcode & 0x00FF
        n = opcode & 0x000F
        x = (opcode & 0x0F00) >> 8
        y = (opcode & 0x00F0) >> 4

        # Execute op

        # CLS
        if opcode == 0x00E0:
            self.display = [0] * (64 * 32)
            self.draw_flag = True

        # RET
        elif opcode == 0x00EE:
            self.pc = self.stack.pop()

        # JP
        elif opcode & 0xF000 == 0x1000:
            self.pc = nnn

        # CALL
        elif opcode & 0xF000 == 0x2000:
            self.stack.append(self.pc)
            self.pc = nnn

        # LD Vx, byte
        elif opcode & 0xF000 == 0x6000:
            self.V[x] = nn

        # ADD Vx, byte
        elif opcode & 0xF000 == 0x7000:
            self.V[x] = (self.V[x] + nn) & 0xFF

        # LD I, addr
        elif opcode & 0xF000 == 0xA000:
            self.I = nnn

        # RND
        elif opcode & 0xF000 == 0xC000:
            self.V[x] = random.randint(0, 255) & nn

        # DRAW
        elif opcode & 0xF000 == 0xD000:

            self.V[0xF] = 0

            for row in range(n):

                sprite = self.memory[self.I + row]

                for col in range(8):

                    if sprite & (0x80 >> col):

                        px = (self.V[x] + col) % 64
                        py = (self.V[y] + row) % 32

                        idx = px + py * 64

                        if self.display[idx]:
                            self.V[0xF] = 1

                        self.display[idx] ^= 1

            self.draw_flag = True

        # Key skip
        elif opcode & 0xF0FF == 0xE09E:

            if self.keys[self.V[x]]:
                self.pc += 2

        elif opcode & 0xF0FF == 0xE0A1:

            if not self.keys[self.V[x]]:
                self.pc += 2

        # Timers
        elif opcode & 0xF0FF == 0xF007:
            self.V[x] = self.delay_timer

        elif opcode & 0xF0FF == 0xF015:
            self.delay_timer = self.V[x]

        elif opcode & 0xF0FF == 0xF018:
            self.sound_timer = self.V[x]

        elif opcode & 0xF0FF == 0xF01E:
            self.I += self.V[x]

        # Set Vx = Vy (copy Vy into Vx)
        elif opcode & 0xF00F == 0x8000:
            self.V[x] = self.V[y]

        # Set Vx = Vx OR Vy (bitwise OR)
        elif opcode & 0xF00F == 0x8001:
            self.V[x] |= self.V[y]

        # Set Vx = Vx AND Vy (bitwise AND)
        elif opcode & 0xF00F == 0x8002:
            self.V[x] &= self.V[y]

        # Set Vx = Vx XOR Vy (bitwise XOR)
        elif opcode & 0xF00F == 0x8003:
            self.V[x] ^= self.V[y]

        # Set Vx = Vx + Vy, VF = carry (1 if overflow, else 0)
        elif opcode & 0xF00F == 0x8004:
            s = self.V[x] + self.V[y]
            self.V[0xF] = 1 if s > 255 else 0
            self.V[x] = s & 0xFF

        # Skip next instruction if Vx == kk
        elif opcode & 0xF000 == 0x3000:
            if self.V[x] == nn:
                self.pc += 2

        # Skip next instruction if Vx != kk
        elif opcode & 0xF000 == 0x4000:
            if self.V[x] != nn:
                self.pc += 2


        # Set Vx = Vx - Vy, VF = 1 if no borrow, else 0
        elif opcode & 0xF00F == 0x8005:
            if self.V[x] >= self.V[y]:
                self.V[0xF] = 1
            else:
                self.V[0xF] = 0

            self.V[x] = (self.V[x] - self.V[y]) & 0xFF


        # Set I to address of font sprite for digit Vx
        elif opcode & 0xF0FF == 0xF029:
            self.I = 0x50 + (self.V[x] * 5)


        # Store BCD of Vx in memory at I, I+1, I+2
        elif opcode & 0xF0FF == 0xF033:
            val = self.V[x]

            self.memory[self.I]     = val // 100
            self.memory[self.I + 1] = (val // 10) % 10
            self.memory[self.I + 2] = val % 10


        # Load V0 to Vx from memory starting at I
        elif opcode & 0xF0FF == 0xF065:
            for i in range(x + 1):
                self.V[i] = self.memory[self.I + i]

        # Wait for keypress
        elif opcode & 0xF0FF == 0xF00A:

            key_pressed = False

            for i in range(16):
                if self.keys[i]:
                    self.V[x] = i
                    key_pressed = True
                    break

            if not key_pressed:
                self.pc -= 2   # repeat instruction

        # Unknown opcode
        else:
            print(f"Unknown opcode: {hex(opcode)} at {hex(self.pc-2)}")

    def draw(self):

        self.screen.fill((0, 0, 0))

        for y in range(32):
            for x in range(64):

                if self.display[x + y * 64]:

                    pygame.draw.rect(
                        self.screen,
                        (255, 255, 255),

                        (
                            x * self.SCALE,
                            y * self.SCALE,
                            self.SCALE,
                            self.SCALE
                        )
                    )

        pygame.display.flip()

        self.draw_flag = False

    def handle_input(self, event):
        keymap = {
            pygame.K_1: 0x1,
            pygame.K_2: 0x2,
            pygame.K_3: 0x3,
            pygame.K_4: 0xC,

            pygame.K_q: 0x4,
            pygame.K_w: 0x5,
            pygame.K_e: 0x6,
            pygame.K_r: 0xD,

            pygame.K_a: 0x7,
            pygame.K_s: 0x8,
            pygame.K_d: 0x9,
            pygame.K_f: 0xE,

            pygame.K_y: 0xA,
            pygame.K_x: 0x0,
            pygame.K_c: 0xB,
            pygame.K_v: 0xF
        }

        if event.key in keymap:

            key = keymap[event.key]

            if event.type == pygame.KEYDOWN:
                self.keys[key] = 1

            elif event.type == pygame.KEYUP:
                self.keys[key] = 0

    def run(self):
        running = True
        cpu_timer = 0

        while running:

            dt = self.clock.tick(self.FPS)
            cpu_timer += dt

            # Events
            for event in pygame.event.get():

                if event.type == pygame.QUIT:
                    running = False

                elif event.type in (pygame.KEYDOWN, pygame.KEYUP):
                    self.handle_input(event)

            # CPU cycles
            while cpu_timer > (1000 / self.CPU_HZ):
                self.cycle()
                cpu_timer -= (1000 / self.CPU_HZ)

            # Timers (60Hz)
            if self.delay_timer > 0:
                self.delay_timer -= 1

            if self.sound_timer > 0:
                self.sound_timer -= 1

            # Draw
            if self.draw_flag:
                self.draw()

        pygame.quit()
        sys.exit()


if __name__ == "__main__":

    if len(sys.argv) < 2:
        print("Usage: python chip8.py rom.ch8")
        sys.exit()

    app = Emulator(sys.argv[1])
    app.run()