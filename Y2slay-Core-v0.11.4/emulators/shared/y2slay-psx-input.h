/* GPL-2.0-or-later. PSX shoulders are game inputs; no fast-forward binding. */
#ifndef Y2SLAY_PSX_INPUT_H
#define Y2SLAY_PSX_INPUT_H
static int y2_psx_shortcut(int *held,uint16_t *buttons) {
    int select= !(*buttons&(1u<<0)),start= !(*buttons&(1u<<3));
    int l2= !(*buttons&(1u<<8)),r2= !(*buttons&(1u<<9));
    int action=y2_chord(held,select,r2,l2,start);
    if(select&&(l2||r2||start))*buttons|=(1u<<0)|(1u<<3)|(1u<<8)|(1u<<9);
    return action;
}
static int y2_psx_controls_check(void) {
    int held=0;uint16_t b;
    b=0xffff^(1u<<8);if(y2_psx_shortcut(&held,&b)!=Y2_NONE || b!=(0xffff^(1u<<8)))return 1;
    b=0xffff^(1u<<9);if(y2_psx_shortcut(&held,&b)!=Y2_NONE || b!=(0xffff^(1u<<9)))return 2;
    b=0xffff^(1u<<0)^(1u<<9);if(y2_psx_shortcut(&held,&b)!=Y2_SAVE || b!=0xffff)return 3;
    b=0xffff^(1u<<0)^(1u<<9);if(y2_psx_shortcut(&held,&b)!=Y2_NONE)return 4;
    held=0;b=0xffff^(1u<<0)^(1u<<8);if(y2_psx_shortcut(&held,&b)!=Y2_LOAD || b!=0xffff)return 5;
    held=0;b=0xffff^(1u<<0)^(1u<<3);if(y2_psx_shortcut(&held,&b)!=Y2_EXIT || b!=0xffff)return 6;
    puts("Y2SLAY_PSX_CONTROLS_PASS L2/R2 native; no fast-forward; state/exit chords suppressed");return 0;
}
#endif
