/* Region-specific addresses, buttons, and UI labels for NMENU (USA vs Japan). */
#pragma once

#ifdef REGION_JP
/* SLPS-02430 PSY-Q & Audio functions */
#define VSync           ((int (*)(int))0x80052230)
#define DrawSync        ((int (*)(int))0x80053f8c)
#define orig_LoadImage  ((int (*)(const RECT *, u32 *))0x80054238)
#define orig_MoveImage  ((int (*)(const RECT *, int, int))0x800542f8)
#define slus_sound_cmd  ((void (*)(void))0x8003e7a8u)
#define LIBPAD          (*(volatile u16 *)0x8009C128u)

/* Japanese PS1 standard: Circle = Confirm, Cross = Cancel */
#define BTN_OK          PAD_CIRCLE
#define BTN_CANCEL      PAD_CROSS

/* Dual-bank 2bpp-in-4bpp CLUT layout (16 rows at VRAM (1008, 432..447)) */
enum {
    CLUT_FONT_WHITE = 0,  /* Bank 0 (lo 2 bits); Bank 1 is pal + 4 */
    CLUT_FONT_YEL   = 1,
    CLUT_FONT_DIM   = 2,
    CLUT_FONT_GREEN = 3,
    CLUT_FONT_RED   = 2,  /* Reuses DIM for stat-down in JP 16-row CLUT budget */
    CLUT_MARBLE     = 8,
    CLUT_SLATE_HI   = 9,
    CLUT_SLATE_LO   = 10,
    CLUT_POP_OFF    = 11,
    CLUT_POP_ON     = 12,
    CLUT_HAND       = 13,
    CLUT_PORTRAIT   = 14,
    CLUT_ELEM       = 15
};

/* Verified Chrono Trigger Japan (SLPS-02430) 8x8 Kana byte-string labels */
#define S_LV       "\xF4\x12"                             /* LV */
#define S_HP       "\xF6\xF8"                             /* HP */
#define S_MP       "\xF7\xF8"                             /* MP */
#define S_TIME     "\x57\x8B\xC9"                         /* じかん */
#define S_G        "\x11"                                 /* G */
#define S_LEVEL    "\xDC\x46\xDA"                         /* レベル */
#define S_PWR      "\xA1\x8B\xD7"                         /* ちから */
#define S_HIT      "\xD3\xAD\xA1\xE1\xA9"                 /* めいちゅう */
#define S_SPD      "\x81\xC1\x95"                         /* はやさ */
#define S_MGC      "\xBD\xD9\xE3\x8F"                     /* まりょく */
#define S_EV       "\x8B\xAD\x83"                         /* かいひ */
#define S_STAM     "\x9F\xAD\xD9\xE3\x8F"                 /* たいりょく */
#define S_MDEF     "\xBD\x89\xA9\x49\xA9\x4D\xE3"         /* まほうぼうぎょ */
#define S_ATK      "\x93\xA9\x51\x8D"                     /* こうげき */
#define S_DEF      "\x49\xA9\x4D\xE3"                     /* ぼうぎょ */
#define S_EXP      "\x91\xAD\x91\xC9\xA1"                 /* けいけんち */
#define S_NEXT     "\xA3\x4D"                             /* つぎ */
#define S_WPN      "\x45\x8D"                             /* ぶき */
#define S_ARM      "\x49\xA9\x4F"                         /* ぼうぐ */
#define S_HLM      "\x8B\x45\xA7"                         /* かぶと */
#define S_ACC      "\xAA\x8E\x9A"                         /* アクセ */
#define S_ITM      "\xAA\xAC\xA4\xD0"                     /* アイテム */
#define S_NOEFF    "\x93\xA9\x8B\xB3\x97"                 /* こうかなし */
#define S_SAVEP    "\x9A\xE5\x44\x71\xAC\xC8\xA6\xBB\xBF" /* セーブポイントのみ */
#define S_P200     "\x5B\xC9\xAD\xC9\xF6\xF8\x75\x73\x73\xE9" /* ぜんいんHP200！ */
#define S_PREST    "\x5B\xC9\xAD\xC9\x8B\xAD\x85\x8F\xE9" /* ぜんいんかいふく！ */
#define S_USED     "\xA3\x8B\xCD\x9F\xE9"                 /* つかった！ */
#define S_NOMP     "\xF7\xF8\x4B\x9F\xD9\xB3\xAD"         /* MPがたりない */
#define S_REST     "\x8B\xAD\x85\x8F\x97\x9F\xE9"         /* かいふくした！ */
#define S_ORG      "\xB3\xD7\x47\x8B\xAF\x9F\xE9"         /* ならべかえた！ */
#define S_CANT     "\xA3\x8B\xAF\xB3\xAD"                 /* つかえない */
#define S_FULL     "\xD5\xA1\xD5\xBB\xAD\xCD\x69\xAD"     /* もちものいっぱい */
#define S_NONE     "\xB3\x97"                             /* なし */
#define S_NONE0    "\xB3\x97"                             /* なし */
#define S_REMOVE   "\x81\x59\x99"                         /* はずす */
#define S_UNEQ     "\x9D\xA9\x43\xCB\x81\x59\x99"         /* そうびをはずす */
#define S_USEMOV   "\xA3\x8B\xA9\xED\xAD\x67\xA9"         /* つかう／いどう */
#define S_SORT     "\x9B\xAD\xD9"                         /* せいり */
#define S_WHOM     "\x5F\xDD\xB5\xA3\x8B\xA9\xEB"         /* だれにつかう？ */
#define S_SORTX    "\xB3\xD7\x47\x8B\xAF"                 /* ならべかえ */
#define S_SWAP     "\xAD\xDD\x8B\xAF\x95\x8D"             /* いれかえさき */
#define S_NOITM    "\xAA\xAC\xA4\xD0\xB3\x97"             /* アイテムなし */
#define S_SINGLE   "\x74\xB5\xC9\xC7\x55\xFB\xF4\xF5\xFC" /* 1にんわざ(LR) */
#define S_MPUSED   "\x97\xE3\xA9\x83\xF7\xF8"             /* しょうひMP */
#define S_CAST     "\xA3\x8B\xA9"                         /* つかう */
#define S_ALLY     "\x5F\xDD\xB5\xA3\x8B\xA9\xEB"         /* だれにつかう？ */
#define S_NODUAL   "\x75\xB5\xC9\xC7\x55\xB3\x97"         /* 2にんわざなし */
#define S_DUALMP   "\x75\xB5\xC9\xC7\x55"                 /* 2にんわざ */
#define S_NOTRIP   "\x76\xB5\xC9\xC7\x55\xB3\x97"         /* 3にんわざなし */
#define S_TRIP     "\x76\xB5\xC9\xC7\x55"                 /* 3にんわざ */
#define S_CFG      "\x92\xC8\x84\xE6\x4E"                 /* コンフィグ */
#define S_BMODE    "\x40\xA6\xDA\xD4\xE5\x66"             /* バトルモード */
#define S_BSPD     "\x40\xA6\xDA\x98\x6B\xE5\x66"         /* バトルスピード */
#define S_MSPD     "\xD2\xCC\x9A\xE5\x56"                 /* メッセージ */
#define S_SND      "\x94\xA8\xC8\x66"                     /* サウンド */
#define S_CUR      "\x8A\xE5\x9C\xDA"                     /* カーソル */
#define S_WAIT     "\xA8\xEA\xAC\xA6"                     /* ウェイト */
#define S_ACTIVE   "\xAA\x8E\xA4\xE6\x44"                 /* アクティブ */
#define S_MONO     "\xD4\xBA\xD6\xDA"                     /* モノラル */
#define S_STEREO   "\x98\xA4\xDC\xB0"                     /* ステレオ */
#define S_MEMORY   "\x8D\xB1\x8F"                         /* きおく */
#define S_RESET    "\xD8\x9A\xCC\xA6"                     /* リセット */
#define S_MUSIC    "\xB1\xC9\x4B\x8F"                     /* おんがく */
#define S_MPSX     "\xB0\xD8\x56\xB2\xDA"                 /* オリジナル */
#define S_MSNES    "\x98\xE5\x84\xE4\xBE"                 /* スーファミ */
#define S_MDRY     "\xB0\x84"                             /* オフ */
#else
/* SLUS-01363 PSY-Q & Audio functions */
#define VSync           ((int (*)(int))0x80051614)
#define DrawSync        ((int (*)(int))0x800530d0)
#define orig_LoadImage  ((int (*)(const RECT *, u32 *))0x8005337c)
#define orig_MoveImage  ((int (*)(const RECT *, int, int))0x8005343c)
#define slus_sound_cmd  ((void (*)(void))0x8003E80Cu)
#define LIBPAD          (*(volatile u16 *)0x80099F18u)

#define BTN_OK          PAD_CROSS
#define BTN_CANCEL      PAD_CIRCLE

enum {
    CLUT_FONT_WHITE = 0,
    CLUT_FONT_YEL   = 1,
    CLUT_FONT_DIM   = 2,
    CLUT_FONT_GREEN = 3,
    CLUT_FONT_RED   = 4,
    CLUT_MARBLE     = 5,
    CLUT_SLATE_HI   = 6,
    CLUT_SLATE_LO   = 7,
    CLUT_POP_OFF    = 8,
    CLUT_POP_ON     = 9,
    CLUT_HAND       = 10,
    CLUT_PORTRAIT   = 11,
    CLUT_ELEM       = 12,
    CLUT_TECH_ICON  = 13
};

#define S_LV       "LV"
#define S_HP       "HP"
#define S_MP       "MP"
#define S_TIME     "TIME"
#define S_G        "G"
#define S_LEVEL    "LEVEL"
#define S_PWR      "PWR"
#define S_HIT      "HIT"
#define S_SPD      "SPD"
#define S_MGC      "MGC"
#define S_EV       "EV"
#define S_STAM     "STAM"
#define S_MDEF     "M DEF"
#define S_ATK      "ATK"
#define S_DEF      "DEF"
#define S_EXP      "EXP"
#define S_NEXT     "NEXT"
#define S_WPN      "WEAPON"
#define S_ARM      "ARMOR"
#define S_HLM      "HELMET"
#define S_ACC      "ACCESSORY"
#define S_ITM      "ITEM"
#define S_NOEFF    "No effect"
#define S_SAVEP    "Use on World Map/SavePt"
#define S_P200     "Party +200 HP!"
#define S_PREST    "Party restored!"
#define S_USED     "Used!"
#define S_NOMP     "Not enough MP"
#define S_REST     "Restored!"
#define S_ORG      "Items organized!"
#define S_CANT     "Can't cast"
#define S_FULL     "Inventory full"
#define S_NONE     "None available"
#define S_NONE0    "None"
#define S_REMOVE   "Remove"
#define S_UNEQ     "Unequip slot"
#define S_USEMOV   "Use/Move"
#define S_SORT     "Organize"
#define S_WHOM     "Use on whom?"
#define S_SORTX    "X:Sort inventory"
#define S_SWAP     "Select slot to swap"
#define S_NOITM    "No items"
#define S_SINGLE   "Single Tech (L/R:Tab)"
#define S_MPUSED   "MP Used:"
#define S_CAST     "X:Cast"
#define S_ALLY     "Select target ally"
#define S_NODUAL   "No Dual Techs"
#define S_DUALMP   "Dual Tech MP Cost"
#define S_NOTRIP   "No Triple Techs"
#define S_TRIP     "Triple Tech"
#define S_CFG      "CONFIG"
#define S_BMODE    "Battle Mode"
#define S_BSPD     "Battle Spd"
#define S_MSPD     "Msg Speed"
#define S_SND      "Sound"
#define S_CUR      "Cursor"
#define S_WAIT     "WAIT"
#define S_ACTIVE   "ACTIVE"
#define S_MONO     "MONO"
#define S_STEREO   "STEREO"
#define S_MEMORY   "MEMORY"
#define S_RESET    "RESET"
#define S_MUSIC    "Music"
#define S_MPSX     "PSX"
#define S_MSNES    "SNES"
#define S_MDRY     "DRY"
#endif
