// The first code that runs in the virtual Mac: a header that says "arm64 Linux kernel", and the
// last steps of the firmware. Page 1 after it holds what main.rs writes there.
.globl _start_code, _start_code_end
.p2align 14
_start_code:
	b	1f
	.long	0
	.quad	0, 0, 0xa, 0, 0, 0
	.ascii	"ARM\x64"
	.long	0
1:	msr	DAIFSet, #15
	adr	x19, _start_code
	add	x19, x19, #0x1000
	ldp	x20, x21, [x19]			// kernel entry, boot arguments
	ldp	x0, x1, [x19, #16]		// memory that belongs at the top of RAM: from, to
	ldr	x2, [x19, #32]			// and its length
2:	ldp	x3, x4, [x0], #16
	stp	x3, x4, [x1], #16
	subs	x2, x2, #16
	b.hi	2b
	add	x19, x19, #40			// the five pointer authentication keys
	ldp	x0, x1, [x19], #16
	msr	s3_0_c2_c1_0, x0
	msr	s3_0_c2_c1_1, x1
	ldp	x0, x1, [x19], #16
	msr	s3_0_c2_c1_2, x0
	msr	s3_0_c2_c1_3, x1
	ldp	x0, x1, [x19], #16
	msr	s3_0_c2_c2_0, x0
	msr	s3_0_c2_c2_1, x1
	ldp	x0, x1, [x19], #16
	msr	s3_0_c2_c2_2, x0
	msr	s3_0_c2_c2_3, x1
	ldp	x0, x1, [x19], #16
	msr	s3_0_c2_c3_0, x0
	msr	s3_0_c2_c3_1, x1
	mrs	x2, SCTLR_EL1			// MMU and caches off
	bic	x2, x2, #1
	bic	x2, x2, #4
	bic	x2, x2, #0x1000
	msr	SCTLR_EL1, x2
	isb
	ic	iallu
	tlbi	vmalle1
	dsb	sy
	isb
	msr	VBAR_EL1, xzr
	msr	TTBR0_EL1, xzr
	msr	TCR_EL1, xzr
	isb
	mov	x0, x21
	mov	x30, x20
	.irp r,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29
	mov	x\r, xzr
	.endr
	br	x30
_start_code_end:
