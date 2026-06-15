"""
GUI для ассемблера, дизассемблера и симулятора i8080.
"""
import os
import sys
import tempfile
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext

from assembler import Assembler, AssemblerError
from disassembler import Disassembler
from cpu import I8080


class I8080Studio(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('i8080 Studio — Ассемблер / Дизассемблер / Симулятор')
        self.geometry('1100x750')
        self.minsize(900, 600)

        self.cpu = I8080()
        self.origin = 0
        self.program_bytes = b''
        self.origin_var = tk.StringVar(value='0')

        self._build_ui()

    def _build_ui(self):
        notebook = ttk.Notebook(self)
        notebook.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)

        self.asm_frame = ttk.Frame(notebook)
        self.dis_frame = ttk.Frame(notebook)
        self.sim_frame = ttk.Frame(notebook)

        notebook.add(self.asm_frame, text='Ассемблер')
        notebook.add(self.dis_frame, text='Дизассемблер')
        notebook.add(self.sim_frame, text='Симулятор')

        self._build_assembler_tab()
        self._build_disassembler_tab()
        self._build_simulator_tab()

        toolbar = ttk.Frame(self)
        toolbar.pack(fill=tk.X, padx=6, pady=(0, 6))
        ttk.Label(toolbar, text='Начальный адрес (.ORG):').pack(side=tk.LEFT)
        ttk.Entry(toolbar, textvariable=self.origin_var, width=10).pack(side=tk.LEFT, padx=4)
        ttk.Button(toolbar, text='Загрузить в симулятор', command=self._load_to_simulator).pack(side=tk.LEFT, padx=8)

    def _build_assembler_tab(self):
        paned = ttk.PanedWindow(self.asm_frame, orient=tk.HORIZONTAL)
        paned.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)

        left = ttk.Frame(paned)
        right = ttk.Frame(paned)
        paned.add(left, weight=1)
        paned.add(right, weight=1)

        ttk.Label(left, text='Исходный код (.asm)').pack(anchor=tk.W)
        self.asm_source = scrolledtext.ScrolledText(left, font=('Consolas', 11), wrap=tk.NONE)
        self.asm_source.pack(fill=tk.BOTH, expand=True)
        self.asm_source.insert(tk.END, '; Пример программы i8080\n.ORG 100h\nSTART:\n    MVI A, 10h\n    OUT 01h\n    HLT\n')

        btn_frame = ttk.Frame(left)
        btn_frame.pack(fill=tk.X, pady=4)
        ttk.Button(btn_frame, text='Открыть...', command=self._open_asm).pack(side=tk.LEFT)
        ttk.Button(btn_frame, text='Сохранить...', command=self._save_asm).pack(side=tk.LEFT, padx=4)
        ttk.Button(btn_frame, text='Ассемблировать', command=self._assemble).pack(side=tk.RIGHT)

        ttk.Label(right, text='Результат (hex + листинг)').pack(anchor=tk.W)
        self.asm_output = scrolledtext.ScrolledText(right, font=('Consolas', 11), wrap=tk.NONE, state=tk.DISABLED)
        self.asm_output.pack(fill=tk.BOTH, expand=True)

        out_btns = ttk.Frame(right)
        out_btns.pack(fill=tk.X, pady=4)
        ttk.Button(out_btns, text='Сохранить .bin', command=self._save_bin).pack(side=tk.LEFT)
        ttk.Button(out_btns, text='→ Дизассемблер', command=self._asm_to_dis).pack(side=tk.RIGHT)

    def _build_disassembler_tab(self):
        paned = ttk.PanedWindow(self.dis_frame, orient=tk.HORIZONTAL)
        paned.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)

        left = ttk.Frame(paned)
        right = ttk.Frame(paned)
        paned.add(left, weight=1)
        paned.add(right, weight=1)

        ttk.Label(left, text='Машинный код (hex байты)').pack(anchor=tk.W)
        self.dis_input = scrolledtext.ScrolledText(left, font=('Consolas', 11), height=10)
        self.dis_input.pack(fill=tk.BOTH, expand=True)

        btn_frame = ttk.Frame(left)
        btn_frame.pack(fill=tk.X, pady=4)
        ttk.Button(btn_frame, text='Загрузить .bin...', command=self._load_bin_to_dis).pack(side=tk.LEFT)
        ttk.Button(btn_frame, text='Дизассемблировать', command=self._disassemble).pack(side=tk.RIGHT)

        ttk.Label(right, text='Дизассемблированный код').pack(anchor=tk.W)
        self.dis_output = scrolledtext.ScrolledText(right, font=('Consolas', 11), wrap=tk.NONE, state=tk.DISABLED)
        self.dis_output.pack(fill=tk.BOTH, expand=True)

    def _build_simulator_tab(self):
        top = ttk.Frame(self.sim_frame)
        top.pack(fill=tk.X, padx=4, pady=4)

        ctrl = ttk.LabelFrame(top, text='Управление')
        ctrl.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 8))
        ttk.Button(ctrl, text='Сброс', command=self._sim_reset).pack(fill=tk.X, padx=4, pady=2)
        ttk.Button(ctrl, text='Шаг ▶', command=self._sim_step).pack(fill=tk.X, padx=4, pady=2)
        ttk.Button(ctrl, text='Запуск ▶▶', command=self._sim_run).pack(fill=tk.X, padx=4, pady=2)
        ttk.Button(ctrl, text='Стоп', command=self._sim_stop).pack(fill=tk.X, padx=4, pady=2)
        ttk.Button(ctrl, text='Загрузить .bin...', command=self._sim_load_bin).pack(fill=tk.X, padx=4, pady=2)

        self.running = False
        self.run_job = None

        reg_frame = ttk.LabelFrame(top, text='Регистры и флаги')
        reg_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.reg_text = tk.Text(reg_frame, font=('Consolas', 12), height=8, width=50, state=tk.DISABLED)
        self.reg_text.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)

        mem_ctrl = ttk.Frame(self.sim_frame)
        mem_ctrl.pack(fill=tk.X, padx=4)
        ttk.Label(mem_ctrl, text='Адрес памяти:').pack(side=tk.LEFT)
        self.mem_addr_var = tk.StringVar(value='0')
        ttk.Entry(mem_ctrl, textvariable=self.mem_addr_var, width=8).pack(side=tk.LEFT, padx=4)
        ttk.Button(mem_ctrl, text='Обновить', command=self._update_memory_view).pack(side=tk.LEFT)

        port_frame = ttk.LabelFrame(mem_ctrl, text='Порт OUT')
        port_frame.pack(side=tk.RIGHT, padx=8)
        self.port_var = tk.StringVar(value='01')
        ttk.Entry(port_frame, textvariable=self.port_var, width=4).pack(side=tk.LEFT, padx=2)
        self.port_value_var = tk.StringVar(value='00')
        ttk.Entry(port_frame, textvariable=self.port_value_var, width=4).pack(side=tk.LEFT, padx=2)

        ttk.Label(self.sim_frame, text='Память').pack(anchor=tk.W, padx=4)
        self.mem_text = scrolledtext.ScrolledText(self.sim_frame, font=('Consolas', 10), height=12, state=tk.DISABLED)
        self.mem_text.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)

        self._setup_port_handler()
        self._sim_reset()

    def _setup_port_handler(self):
        def out_handler(port):
            val = self.cpu.state.a
            self.port_var.set(f'{port:02X}')
            self.port_value_var.set(f'{val:02X}')

        for p in range(256):
            self.cpu.ports_out[p] = out_handler

    def _parse_origin(self) -> int:
        try:
            return int(self.origin_var.get().strip().replace('h', '').replace('H', ''), 0)
        except ValueError:
            return 0

    def _assemble(self):
        source = self.asm_source.get('1.0', tk.END)
        try:
            assembler = Assembler()
            with tempfile.NamedTemporaryFile(mode='w', suffix='.asm', delete=False, encoding='utf-8') as f:
                f.write(source)
                asm_path = f.name
            out_path = asm_path + '.bin'
            assembler.assemble_file(asm_path, out_path)

            with open(out_path, 'rb') as f:
                self.program_bytes = f.read()

            origin = self._parse_origin()
            for line in source.splitlines():
                if line.strip().upper().startswith('.ORG'):
                    parts = line.strip().split()
                    if len(parts) >= 2:
                        origin = int(parts[1].replace('h', '').replace('H', ''), 0)
                        break
            self.origin = origin
            self.origin_var.set(f'{origin:04X}h')

            hex_dump = ' '.join(f'{b:02X}' for b in self.program_bytes)
            listing = Disassembler(origin).disassemble_to_string(self.program_bytes)

            self.asm_output.config(state=tk.NORMAL)
            self.asm_output.delete('1.0', tk.END)
            self.asm_output.insert(tk.END, f'; Размер: {len(self.program_bytes)} байт, ORG={origin:04X}h\n\n')
            self.asm_output.insert(tk.END, f'HEX: {hex_dump}\n\n')
            self.asm_output.insert(tk.END, listing)
            self.asm_output.config(state=tk.DISABLED)

            self.dis_input.delete('1.0', tk.END)
            self.dis_input.insert(tk.END, hex_dump)

            os.unlink(asm_path)
            os.unlink(out_path)
            messagebox.showinfo('Ассемблер', f'Успешно! {len(self.program_bytes)} байт.')
        except AssemblerError as e:
            messagebox.showerror('Ошибка ассемблирования', str(e))
        except Exception as e:
            messagebox.showerror('Ошибка', str(e))

    def _disassemble(self):
        text = self.dis_input.get('1.0', tk.END)
        data = self._parse_hex(text)
        if not data:
            messagebox.showwarning('Дизассемблер', 'Нет данных для дизассемблирования')
            return
        origin = self._parse_origin()
        listing = Disassembler(origin).disassemble_to_string(data)
        self.dis_output.config(state=tk.NORMAL)
        self.dis_output.delete('1.0', tk.END)
        self.dis_output.insert(tk.END, listing)
        self.dis_output.config(state=tk.DISABLED)

    def _parse_hex(self, text: str) -> bytes:
        cleaned = text.replace(',', ' ').replace('\n', ' ').replace(';', ' ')
        parts = cleaned.split()
        result = bytearray()
        for p in parts:
            p = p.strip().upper().rstrip('H')
            if not p:
                continue
            try:
                result.append(int(p, 16) & 0xFF)
            except ValueError:
                pass
        return bytes(result)

    def _load_to_simulator(self):
        if self.program_bytes:
            self._load_program(self.program_bytes, self._parse_origin())
        else:
            data = self._parse_hex(self.dis_input.get('1.0', tk.END))
            if data:
                self._load_program(data, self._parse_origin())
            else:
                messagebox.showinfo('Симулятор', 'Сначала ассемблируйте или загрузите программу')

    def _load_program(self, data: bytes, origin: int):
        self.cpu.reset(pc=origin, sp=0xFFFF)
        self.cpu.load_program(data, origin)
        self.origin = origin
        self.mem_addr_var.set(f'{origin:04X}')
        self._update_sim_display()
        messagebox.showinfo('Симулятор', f'Загружено {len(data)} байт по адресу {origin:04X}h')

    def _sim_reset(self):
        origin = self._parse_origin()
        self.cpu.reset(pc=origin, sp=0xFFFF)
        if self.program_bytes:
            self.cpu.load_program(self.program_bytes, origin)
        self.running = False
        self._update_sim_display()

    def _sim_step(self):
        if not self.cpu.state.halted:
            self.cpu.step()
        self._update_sim_display()

    def _sim_run(self):
        if self.running:
            return
        self.running = True
        self._sim_run_loop()

    def _sim_run_loop(self):
        if not self.running or self.cpu.state.halted:
            self.running = False
            self._update_sim_display()
            return
        for _ in range(100):
            if self.cpu.state.halted:
                break
            self.cpu.step()
        self._update_sim_display()
        self.run_job = self.after(10, self._sim_run_loop)

    def _sim_stop(self):
        self.running = False
        if self.run_job:
            self.after_cancel(self.run_job)

    def _update_sim_display(self):
        self.reg_text.config(state=tk.NORMAL)
        self.reg_text.delete('1.0', tk.END)
        self.reg_text.insert(tk.END, self.cpu.get_registers_display())
        self.reg_text.config(state=tk.DISABLED)
        self._update_memory_view()

    def _update_memory_view(self):
        try:
            addr = int(self.mem_addr_var.get().strip().replace('h', ''), 0)
        except ValueError:
            addr = 0
        lines = self.cpu.get_memory_dump(addr, 256)
        self.mem_text.config(state=tk.NORMAL)
        self.mem_text.delete('1.0', tk.END)
        self.mem_text.insert(tk.END, '\n'.join(lines))
        self.mem_text.config(state=tk.DISABLED)

    def _open_asm(self):
        path = filedialog.askopenfilename(filetypes=[('ASM files', '*.asm'), ('All', '*.*')])
        if path:
            with open(path, encoding='utf-8') as f:
                self.asm_source.delete('1.0', tk.END)
                self.asm_source.insert(tk.END, f.read())

    def _save_asm(self):
        path = filedialog.asksaveasfilename(defaultextension='.asm', filetypes=[('ASM', '*.asm')])
        if path:
            with open(path, 'w', encoding='utf-8') as f:
                f.write(self.asm_source.get('1.0', tk.END))

    def _save_bin(self):
        if not self.program_bytes:
            messagebox.showwarning('Сохранение', 'Нет данных')
            return
        path = filedialog.asksaveasfilename(defaultextension='.bin')
        if path:
            with open(path, 'wb') as f:
                f.write(self.program_bytes)

    def _asm_to_dis(self):
        self._disassemble()

    def _load_bin_to_dis(self):
        path = filedialog.askopenfilename(filetypes=[('Binary', '*.bin'), ('All', '*.*')])
        if path:
            with open(path, 'rb') as f:
                data = f.read()
            self.program_bytes = data
            self.dis_input.delete('1.0', tk.END)
            self.dis_input.insert(tk.END, ' '.join(f'{b:02X}' for b in data))

    def _sim_load_bin(self):
        path = filedialog.askopenfilename(filetypes=[('Binary', '*.bin'), ('All', '*.*')])
        if path:
            with open(path, 'rb') as f:
                data = f.read()
            self.program_bytes = data
            self._load_program(data, self._parse_origin())


def main():
    app = I8080Studio()
    app.mainloop()


if __name__ == '__main__':
    main()
