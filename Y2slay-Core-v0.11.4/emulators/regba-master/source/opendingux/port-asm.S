.global ReGBA_MakeCodeVisible

.set noat
.set noreorder

.ent ReGBA_MakeCodeVisible

# Register assignment:
# $4 = parameter #1: void* Code
# $5 = parameter #2: unsigned int CodeLength
# Clobbered: $1, $2, $4, $5
ReGBA_MakeCodeVisible:
#if defined(MIPS_32R2) && !defined(MIPS_XBURST)
  rdhwr $1, $1            # read SYNCI_Step into $1
  beq   $1, $0, 2f        # no need to use SYNCI? return
  addiu $2, $1, -1

  beq   $5, $0, 2f
  add   $5, $4, $5        # $5 is now End, derived from CodeLength (delay)
  nor   $2, $2, $0        # $2 is now the mask to use to round $4 down
  and   $4, $4, $2        # Round $4 down to the cache line containing it

  # The rounding down was necessary above in order to allow a partial
  # cache line near the end of the code to be flushed. Otherwise, it may
  # have been ignored after flushing one cache line's worth of bytes.
  # Consider:
  # Cache line 1 |                [flushflushflushf]
  # Cache line 2 | lushflushflu
  # Cache line 2 does not start a line to be flushed, so it isn't flushed.
  # The rounding down is required to make it this instead:
  # Cache line 1 |[padpadpadpadpad flushglushflushf]
  # Cache line 2 |[lushflushflu                    ]
  
  # Now git 'er done.
1:
.set mips32r2
  synci ($4)              # Combined Data Writeback-Instruction Invalidate (R2)
.set mips0
  addu  $4, $4, $1        # go to the next cache line
  sltu  $2, $4, $5        # if Code < End
  bne   $2, $0, 1b        #   goto 1
  nop                     # cannot delay usefully here

  sync                    # guard against memory hazards

2:
.set mips32r2
  jr.hb $ra               # return to caller, while guarding against
                          #   instruction hazards
.set mips0
  nop                     # cannot delay usefully here
#else
  # Issue the cacheflush kernel call. Preserve registers first.
  addiu $sp, $sp, -88
  sw    $ra, 16($sp)
  sw    $3, 20($sp)
  sw    $6, 24($sp)                # preserve the GBA PC register
  sw    $7, 28($sp)
  sw    $8, 32($sp)
  sw    $9, 36($sp)
  sw    $10, 40($sp)
  sw    $11, 44($sp)
  sw    $12, 48($sp)
  sw    $13, 52($sp)
  sw    $14, 56($sp)
  sw    $15, 60($sp)
  sw    $24, 64($sp)
  sw    $25, 68($sp)
  sw    $18, 72($sp)
  sw    $28, 76($sp)
  sw    $30, 80($sp)

  # Pass $4 and $5 through to the call.
  jal   cacheflush
  ori   $6, $0, 3                 # parameter #3: BCACHE (1|2) (branch delay)

  lw    $ra, 16($sp)               # restore the return address first, because
  lw    $3, 20($sp)                # restoring it last would cause an interlock
  lw    $6, 24($sp)                # $6 = GBA PC, also restore this early
  lw    $7, 28($sp)
  lw    $8, 32($sp)
  lw    $9, 36($sp)
  lw    $10, 40($sp)
  lw    $11, 44($sp)
  lw    $12, 48($sp)
  lw    $13, 52($sp)
  lw    $14, 56($sp)
  lw    $15, 60($sp)
  lw    $24, 64($sp)
  lw    $25, 68($sp)
  lw    $18, 72($sp)
  lw    $28, 76($sp)
  lw    $30, 80($sp)

  jr    $ra                       # return to the caller
  addiu $sp, $sp, 88              # adjust the stack back (branch delay)
#endif

.end ReGBA_MakeCodeVisible
