"""Templates for Variasi 3: Teks Asal Akhi (Ayat Demi Ayat + Seksyen Mufti Menk).

Seluruh teks asal dikekalkan 100%. Hanya HOOK (ayat pembuka) dijana semula
setiap jam supaya Threads tidak mengesan hantaran berulang sebagai spam.
Tiada lampiran imej bagi Variasi 3.
"""

from typing import Dict, List

# No image attachments required for Variasi 3
VARIASI_3_IMAGES: List[str] = []

# Hook asal daripada teks akhi (digunakan sebagai fallback jika AI gagal)
FIXED_HOOK: str = "Nak Improve English skill korang??"

# Badan ayat ASAL akhi - KEKAL 100%, tidak diubah oleh AI
FIXED_BODY: str = (
    "Try belajar pakai website saya... konsep saya buat adalah kena hafal ayat demi ayat... "
    "Mmg teori hafal ayat demi ayat ni lebih berkesan berbanding kita hafal word by word... "
    "Harga murah2 jer RM50 setahun...\n\n"
    "Ada juga Seksyen video perbualan harian dan Seksyen special iaitu majlis ilmu oleh Mufti Menk "
    "2 subtitle melayu dan english, khas utk tambah vocarbulary...\n\n"
    "Jemput singgah website:\n\n"
    "bijakenglish.imat.my"
)

TEMPLATES_V3: List[Dict[str, str]] = [
    {
        "name": "teks_asal_mufti_menk_dan_hafal_ayat",
        "hook": FIXED_HOOK,
        "core": FIXED_BODY,
    },
]
