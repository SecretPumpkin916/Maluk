/* Maluk user program: hello — minimal ring-3 syscall demo.
 * Assembles as a flat binary at user VA 0x4000_0000.  No libc, no linker
 * script beyond .org: the Malus ELF loader copies PT_LOAD bytes verbatim.
 *
 * ABI: RAX = opcode, RDI/RSI/RDX = args.  OP_WRITE = 1, OP_EXIT = 0. */

.code64
.section .text
.global _start
_start:
    leaq msg(%rip), %rsi
    movq $msg_len, %rdx
    movq $1, %rdi                  /* stdout */
    movq $1, %rax                  /* OP_WRITE */
    syscall

    xorq %rdi, %rdi                /* exit code 0 */
    movq $0, %rax                  /* OP_EXIT */
    syscall
1:  hlt
    jmp 1b

msg:
    .ascii "hello from Maluk\n"
    .equ msg_len, . - msg
