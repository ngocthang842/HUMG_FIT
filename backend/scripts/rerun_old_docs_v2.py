# -*- coding: utf-8 -*-
"""
Chạy lại OCR bằng bộ model V2 (picodet-6cls-paddle-v2.0) cho toàn bộ
các ảnh học bạ cũ còn gắn nhãn model_version != 'picodet-6cls-paddle-v2.0'.
Đồng thời đảm bảo tài khoản Đặng Ngọc Thắng (thangdangngoc842@gmail.com)
có mật khẩu mặc định Mda@2026! để đăng nhập nhanh 1 chạm khi demo.
"""
import asyncio
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import delete, select

from app.core.security import hash_password
from app.core.storage import storage_service
from app.core.vn_text import remove_accents
from app.db.session import AsyncSessionLocal
from app.models import (
    AdmissionProfile,
    OcrJob,
    TranscriptDocument,
    TranscriptScore,
    User,
)
from app.ocr.paddle_provider import PaddleProvider
from app.services.alerts import recompute_profile_alerts

TARGET_VERSION = "picodet-6cls-paddle-v2.0"


async def main() -> None:
    provider = PaddleProvider()
    provider.model_version = TARGET_VERSION
    print(f"Loaded V2 PaddleProvider (version={TARGET_VERSION})", flush=True)

    async with AsyncSessionLocal() as db:
        # 1. Đảm bảo tài khoản Đặng Ngọc Thắng sẵn sàng đăng nhập nhanh
        u = (
            await db.execute(select(User).where(User.email == "thangdangngoc842@gmail.com"))
        ).scalar_one_or_none()
        if u:
            u.full_name = "Đặng Ngọc Thắng"
            u.password_hash = hash_password("Mda@2026!")
            u.is_active = True
            p_u = (
                await db.execute(select(AdmissionProfile).where(AdmissionProfile.user_id == u.id))
            ).scalar_one_or_none()
            if p_u and not p_u.full_name:
                p_u.full_name = "Đặng Ngọc Thắng"
                p_u.full_name_unaccent = remove_accents("Đặng Ngọc Thắng")
            print(f"Updated demo login for {u.email} -> Đặng Ngọc Thắng", flush=True)

        # 2. Lấy toàn bộ document còn ở bản cũ
        docs = (
            await db.execute(
                select(TranscriptDocument)
                .where(
                    (TranscriptDocument.model_version != TARGET_VERSION)
                    | (TranscriptDocument.model_version.is_(None))
                )
                .order_by(TranscriptDocument.id.asc())
            )
        ).scalars().all()

        print(f"Found {len(docs)} documents to re-run with V2...", flush=True)
        affected_profile_ids: set[int] = set()
        updated_count = 0

        for idx, doc in enumerate(docs, start=1):
            prof = (
                await db.execute(select(AdmissionProfile).where(AdmissionProfile.id == doc.profile_id))
            ).scalar_one_or_none()
            if not prof:
                continue

            try:
                jpg_bytes = storage_service.get_bytes(doc.object_key)
            except Exception as e:
                print(f"  [SKIP] doc#{doc.id} missing file ({doc.object_key}): {e}", flush=True)
                continue
            ocr_res = provider.extract(
                jpg_bytes,
                hint_name=prof.full_name or "",
                hint_grade=doc.grade_level,
            )

            doc.ocr_student_name = ocr_res.student_name
            doc.ocr_class_name = ocr_res.class_name
            doc.ocr_grade_level = ocr_res.grade_level
            doc.boxes_json = [b.model_dump() for b in ocr_res.boxes]
            doc.name_bbox = ocr_res.student_name_bbox
            doc.class_bbox = ocr_res.class_bbox
            doc.model_version = TARGET_VERSION

            await db.execute(delete(TranscriptScore).where(TranscriptScore.document_id == doc.id))
            for s in ocr_res.subjects:
                db.add(
                    TranscriptScore(
                        profile_id=prof.id,
                        document_id=doc.id,
                        grade_level=doc.grade_level,
                        subject_code=s.code,
                        raw_name=s.raw_name,
                        ocr_hk1=s.hk1,
                        ocr_hk2=s.hk2,
                        ocr_cn=s.cn,
                        confirmed_hk1=s.hk1,
                        confirmed_hk2=s.hk2,
                        confirmed_cn=s.cn,
                        conf=s.conf,
                        cell_bbox=s.cell_bbox,
                        hk1_bbox=s.hk1_bbox,
                        hk2_bbox=s.hk2_bbox,
                        is_edited=False,
                    )
                )

            db.add(
                OcrJob(
                    document_id=doc.id,
                    status="done",
                    model_version=TARGET_VERSION,
                    elapsed_ms=ocr_res.elapsed_ms,
                    finished_at=datetime.now(timezone.utc),
                )
            )
            affected_profile_ids.add(prof.id)
            updated_count += 1
            print(
                f"  [{idx:02d}/{len(docs)}] doc#{doc.id} {prof.profile_code or prof.id} ({prof.full_name}) "
                f"L{doc.grade_level}: name='{ocr_res.student_name}' class='{ocr_res.class_name}' "
                f"({len(ocr_res.subjects)} môn, {ocr_res.elapsed_ms} ms)",
                flush=True,
            )

        await db.flush()
        for pid in sorted(affected_profile_ids):
            prof = (
                await db.execute(select(AdmissionProfile).where(AdmissionProfile.id == pid))
            ).scalar_one_or_none()
            if prof:
                await recompute_profile_alerts(db, prof)

        # 3. Bù mã MDA26-XXXXXX cho bất kỳ hồ sơ nào còn profile_code IS NULL
        existing_codes = {
            r[0]
            for r in (
                await db.execute(
                    select(AdmissionProfile.profile_code).where(AdmissionProfile.profile_code.isnot(None))
                )
            ).all()
        }
        null_profs = (
            await db.execute(
                select(AdmissionProfile)
                .where(AdmissionProfile.profile_code.is_(None))
                .order_by(AdmissionProfile.id.asc())
            )
        ).scalars().all()
        for np in null_profs:
            seq = int(np.id or 1)
            while f"MDA26-{seq:06d}" in existing_codes:
                seq += 1
            np.profile_code = f"MDA26-{seq:06d}"
            existing_codes.add(np.profile_code)
            print(f"Backfilled profile_code id={np.id} ({np.full_name}) -> {np.profile_code}", flush=True)

        await db.commit()
        print(f"RERUN_COMPLETE: {updated_count}/{len(docs)} documents updated to {TARGET_VERSION}", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
