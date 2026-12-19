
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.database import SessionLocal
from app.models.kamus_term import KamusTerm
from app.models.kamus_term_reference import KamusTermReference
from app.models.literature_reference import LiteratureReference


REFERENCES = [
    {
        "reference_code": "[1]",
        "title": "Pusako tinggi dan gadai",
        "source_detail": (
            "Khairuddin dkk. · El-Usrah: Jurnal Hukum Keluarga · hlm. 564"
        )
    },
    {
        "reference_code": "[2]",
        "title": "Asal-usul pusako randah",
        "source_detail": (
            "Halimatussa'diyah dkk. · HTS Teologiese Studies · 80(1), 2024"
        )
    },
    {
        "reference_code": "[3]",
        "title": "Alam Terkembang Jadi Guru",
        "source_detail": (
            "A.A. Navis · Adat dan Kebudayaan Minangkabau · 1984"
        )
    }
]


TERMS = [
    {
        "name": "Ganggam Bauntuak",
        "category": "Pusaka",
        "minang_definition": (
            "Hak mamakai harato kaum nan alah dibagi untuak digarap."
        ),
        "indonesia_definition": (
            "Hak mengusahakan bagian pusaka kaum tanpa memindahkan "
            "kepemilikannya."
        ),
        "example": "“Sawah ko diganggam bauntuak dek keluarga kami.”",
        "explanation": (
            "Istilah ini merujuk pada hak mengusahakan bagian pusaka kaum. "
            "Penerapan dan batas haknya dapat berbeda menurut nagari."
        ),
        "referenceIds": ["[3]"]
    },
    {
        "name": "Kemenakan",
        "category": "Kekerabatan",
        "minang_definition": (
            "Anak dari saudaro padusi dalam hubungan jo mamak."
        ),
        "indonesia_definition": (
            "Anak dari saudara perempuan seseorang; dalam adat matrilineal, "
            "hubungan ini terkait dengan mamak."
        ),
        "example": "“Kemenakan datang menemui mamak di rumah gadang.”",
        "explanation": (
            "Kemenakan adalah anak dari saudara perempuan seseorang. "
            "Hubungan dan peran dalam kaum perlu dipahami menurut konteks "
            "setempat."
        ),
        "referenceIds": ["[3]"]
    },
    {
        "name": "Mamak",
        "category": "Kekerabatan",
        "minang_definition": "Saudaro laki-laki dari mandeh.",
        "indonesia_definition": (
            "Saudara laki-laki ibu; dalam adat, perannya dapat berkaitan "
            "dengan tanggung jawab terhadap kemenakan dan kaum."
        ),
        "example": (
            "“Mamak mengajak kemenakan membicarakan riwayat pusaka.”"
        ),
        "explanation": (
            "Mamak adalah saudara laki-laki ibu. Peran dan tanggung jawab "
            "adatnya tidak selalu sama di setiap nagari."
        ),
        "referenceIds": ["[3]"]
    },
    {
        "name": "Pagang Gadai",
        "category": "Pusaka",
        "minang_definition": (
            "Harato nan dipagang dek pihak lain salamo gadai."
        ),
        "indonesia_definition": (
            "Penguasaan sementara atas harta berdasarkan kesepakatan gadai; "
            "riwayat dan ketentuan perlu ditanyakan kepada pemangku adat."
        ),
        "example": (
            "“Riwayat pagang gadai itu dibicarakan dalam kaum.”"
        ),
        "explanation": (
            "Pagang gadai berkaitan dengan penguasaan sementara berdasarkan "
            "kesepakatan. Jangan gunakan ringkasan ini sebagai dasar "
            "keputusan atau transaksi."
        ),
        "referenceIds": ["[1]"]
    },
    {
        "name": "Pusako Rendah",
        "category": "Pusaka",
        "minang_definition": (
            "Harato hasil pancarian nan asalnyo dapek ditelusuri."
        ),
        "indonesia_definition": (
            "Harta perolehan yang asal-usul dan pewarisannya perlu ditelusuri "
            "dalam keluarga."
        ),
        "example": (
            "“Asal pusako randah ko dicatat dari cerita keluarga.”"
        ),
        "explanation": (
            "Istilah ini digunakan untuk membahas harta hasil pencarian. "
            "Penetapan status dan pewarisan harus dilihat bersama bukti dan "
            "konteks nagari."
        ),
        "referenceIds": ["[2]"]
    },
    {
        "name": "Pusako Tinggi",
        "category": "Pusaka",
        "minang_definition": (
            "Harato pusako kaum nan turun-tamurun dari garis mandeh."
        ),
        "indonesia_definition": (
            "Harta pusaka kaum yang diwariskan antargenerasi melalui garis "
            "keturunan ibu."
        ),
        "example": (
            "“Sawah kaum ko pusako tinggi nan dipaliharo basamo.”"
        ),
        "explanation": (
            "Pusako tinggi merujuk pada pusaka kaum yang diwariskan melalui "
            "garis ibu. Contoh atau penetapan status perlu diperiksa menurut "
            "adat setempat."
        ),
        "referenceIds": ["[1]"]
    },
    {
        "name": "Sako",
        "category": "Gelar adat",
        "minang_definition": "Gala adat nan diwariskan dalam kaum.",
        "indonesia_definition": (
            "Warisan gelar adat, bukan benda atau tanah."
        ),
        "example": (
            "“Sako diwariskan dalam kaum menurut adat nan berlaku.”"
        ),
        "explanation": (
            "Sako adalah warisan gelar adat. Tata cara dan tanggung jawab "
            "yang menyertainya mengikuti ketentuan kaum dan nagari."
        ),
        "referenceIds": ["[3]"]
    }
]


def seed_kamus():
    db = SessionLocal()

    try:
        with db.begin():
            # Seed referensi literatur
            references_by_code = {}

            for reference_data in REFERENCES:
                reference = db.query(LiteratureReference).filter_by(
                    reference_code=reference_data["reference_code"]
                ).one_or_none()

                if reference is None:
                    reference = LiteratureReference(**reference_data)
                    db.add(reference)
                else:
                    reference.title = reference_data["title"]
                    reference.source_detail = reference_data["source_detail"]

                references_by_code[
                    reference_data["reference_code"]
                ] = reference

            db.flush()

            # Seed istilah adat
            terms_by_name = {}

            for term_data in TERMS:
                term = db.query(KamusTerm).filter_by(
                    name=term_data["name"]
                ).one_or_none()

                if term is None:
                    term = KamusTerm(
                        name=term_data["name"],
                        category=term_data["category"],
                        minang_definition=term_data["minang_definition"],
                        indonesia_definition=term_data["indonesia_definition"],
                        example=term_data["example"],
                        explanation=term_data["explanation"]
                    )
                    db.add(term)
                else:
                    term.category = term_data["category"]
                    term.minang_definition = term_data["minang_definition"]
                    term.indonesia_definition = term_data["indonesia_definition"]
                    term.example = term_data["example"]
                    term.explanation = term_data["explanation"]

                terms_by_name[term_data["name"]] = term

            db.flush()

            # Sinkronisasi relasi istilah dan referensi
            for term_data in TERMS:
                term = terms_by_name[term_data["name"]]

                term.literature_references = [
                    references_by_code[reference_code]
                    for reference_code in term_data["referenceIds"]
                ]

            db.flush()

            # Hitung data setelah seed
            counts = (
                db.query(KamusTerm).count(),
                db.query(LiteratureReference).count(),
                db.query(KamusTermReference).count()
            )

        print("Seed Kamus Adat berhasil!")
        print(f"Istilah tersedia: {counts[0]}")
        print(f"Referensi tersedia: {counts[1]}")
        print(f"Relasi tersedia: {counts[2]}")

    except Exception:
        db.rollback()
        print("Seed gagal. Transaksi dibatalkan.")
        raise

    finally:
        db.close()


if __name__ == "__main__":
    seed_kamus()
