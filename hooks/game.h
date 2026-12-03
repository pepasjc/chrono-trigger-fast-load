/* Chrono Trigger (USA SLUS-01363 / Japan SLPS-02430) functions and data the hooks use. */
#ifndef GAME_H
#define GAME_H

typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;

#ifdef REGION_JP
#define g_strcpy       ((char *(*)(char *, const char *))0x8004aaa0)
#define g_strcmp       ((int (*)(const char *, const char *))0x8004aa90)
#define g_malloc       ((void *(*)(u32))0x800590f0)
#define VSync          ((int (*)(int))0x80052230)
#define CdPosToInt     ((int (*)(const u8 *))0x8004ecf0)
#define CdIntToPos     ((u8 *(*)(int, u8 *))0x8004ebec)

/* game's CD layer */
#define name_normalize ((void (*)(char *))0x8003b724)
#define cd_stop_stream ((void (*)(void))0x8003fcd8)
#define cdq_pause      ((int (*)(int))0x8003d11c)
#define cdq_read       ((int (*)(void *, int, u8 *))0x8003d378)
#define cd_wait_idle   ((void (*)(void))0x8003bb10)

#define FILES          ((FileEnt *)0x8005AE30)
#define NFILES         0x47
#else
#define g_strcpy       ((char *(*)(char *, const char *))0x8004ab24)
#define g_strcmp       ((int (*)(const char *, const char *))0x8004ab14)
#define g_malloc       ((void *(*)(u32))0x80056d64)
#define VSync          ((int (*)(int))0x80051614)
#define CdPosToInt     ((int (*)(const u8 *))0x8004e664)
#define CdIntToPos     ((u8 *(*)(int, u8 *))0x80050c54)

/* game's CD layer */
#define name_normalize ((void (*)(char *))0x8003b788)
#define cd_stop_stream ((void (*)(void))0x8003fd3c)
#define cdq_pause      ((int (*)(int))0x8003d180)
#define cdq_read       ((int (*)(void *, int, u8 *))0x8003d3dc)
#define cd_wait_idle   ((void (*)(void))0x8003bb74)

#define FILES          ((FileEnt *)0x800589DC)
#define NFILES         0x57
#endif

/* Fixed slot count in ResPack.off[] so ResPack layout and ram8.bin are identical across regions. */
#define RES_OFF_SLOTS  0x57

typedef struct {
    char name[32];
    u8 *msf;
    int nsect;
} FileEnt;

/* inflate's direct lookup tables: lfast 1 << lfb entries (lfb >= 7), dfast
 * 1 << dfb, lsym 288, lsub 640 (2nd-level subtables for codes > lfb bits). */
typedef struct {
    u16 *lfast, *dfast, *lsym, *lsub;
    int lfb, dfb;
} Tabs;
int inflate(u8 *out, const u8 *in, const u8 *lim, const Tabs *tb);

#endif
