/* Maluk user program: sysinfo — reports the ABI version and raw TSC.
 * Demonstrates OP_IDENTITY (2), OP_UPTIME (8), OP_WRITE (1), OP_EXIT (0).
 * All string data is RIP-relative and lives inside the loaded image. */

.code64
.section .text
.global _start
_start:
    /* "Maluk sysinfo\n" */
    leaq s_banner(%rip), %rsi
    movq $s_banner_len, %rdx
    call put

    /* ABI version = OP_IDENTITY */
    movq $2, %rax
    syscall
    call putnum

    /* uptime = raw TSC */
    movq $8, %rax
    syscall
    call putnum

    xorq %rdi, %rdi
    movq $0, %rax
    syscall
1:  hlt
    jmp 1b

/* rsi = ptr, rdx = len */
put:
    movq $1, %rdi
    movq $1, %rax
    syscall
    ret

/* rax = number; decimal + newline */
putnum:
    leaq numbuf(%rip), %rdi
    addq $20, %rdi
    movq $10, %r10
    xorq %r11, %r11
1:  xorq %rdx, %rdx
    divq %r10
    addb $'0', %dl
    decq %rdi
    movb %dl, (%rdi)
    incq %r11
    testq %rax, %rax
    jnz 1b
    movq %rdi, %rsi
    movq %r11, %rdx
    call put
    leaq nl(%rip), %rsi
    movq $1, %rdx
    call put
    ret

.section .rodata
s_banner: .ascii "Maluk sysinfo\n"
    .equ s_banner_len, . - s_banner
nl:     .byte 0x0A
.section .bss
numbuf: .skip 20
