; A boot sector that tells what the BIOS sees: tools/bios_nvr.py boots it from A: after setting
; up a preset's BIOS. Booting at all shows the diskette controller and drive work. It then asks
; INT 13h for the parameters of the first hard disk (80h) and prints, in text mode 3 (or mode 7
; on a monochrome adapter):
;
;   86PROBE HD OK    a hard disk is there (IDE, SCSI or XT-IDE, as its ROM reports it)
;   86PROBE NO HD    the BIOS has no hard disk: a disabled controller, or a drive type of None
;
; nasm -f bin lib/probe.asm -o probe.bin   (lib/probe.py carries the assembled bytes)
        bits 16
        org 0x7c00
start:
        cli
        xor ax, ax
        mov ds, ax
        mov ss, ax
        mov sp, 0x7c00
        sti
        int 0x11                ; equipment word: bits 4-5 = 11 for a monochrome adapter
        and al, 0x30
        cmp al, 0x30
        mov ax, 0x0003
        jne .mode
        mov al, 0x07
.mode:  int 0x10                ; text mode, also leaving a graphics-mode BIOS logo
        mov si, banner
        call puts
        mov ah, 0x08
        mov dl, 0x80
        xor di, di
        mov es, di
        int 0x13
        mov si, nohd
        jc .done
        test dl, dl
        jz .done
        and cl, 0x3f            ; sectors per track: Phoenix 4.04 answers CF=0, DL=1 with
        jz .done                ; CX=0 when every drive type is None
        mov si, hdok
.done:  call puts
.halt:  hlt
        jmp .halt

puts:   lodsb
        test al, al
        jz .ret
        mov ah, 0x0e
        mov bx, 0x0007
        int 0x10
        jmp puts
.ret:   ret

banner: db "86PROBE ", 0
hdok:   db "HD OK", 13, 10, 0
nohd:   db "NO HD", 13, 10, 0

        times 510 - ($ - $$) db 0
        dw 0xaa55
