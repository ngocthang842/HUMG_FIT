# -*- coding: utf-8 -*-
"""
Nạp bổ sung 24 ảnh học bạ thật mới (tập test mở rộng lên 49 ảnh) thành 16 bộ hồ sơ học sinh mới
(MDA26-490001 .. MDA26-490016) vào Database (PostgreSQL trên VPS hoặc SQLite local).

AN TOÀN TUYỆT ĐỐI:
  - CHỈ thêm mới hoặc cập nhật đúng 16 mã hồ sơ MDA26-490001..MDA26-490016.
  - TUYỆT ĐỐI KHÔNG xóa hay đụng chạm tới 13 hồ sơ cũ (MDA26-250001..250013), tài khoản admin/cán bộ
    hay bất kỳ hồ sơ thí sinh thật nào đang có trên hệ thống!
"""
import asyncio
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select

from app.core.config import settings
from app.core.security import encrypt_pii, hash_lookup, hash_password
from app.core.storage import storage_service
from app.core.vn_text import remove_accents
from app.db.session import AsyncSessionLocal
from app.models import (
    AdmissionProfile,
    AdmissionRound,
    ApplicationWish,
    Major,
    OcrJob,
    Role,
    SubjectCombination,
    TranscriptDocument,
    TranscriptScore,
    User,
    UserRole,
)
from app.ocr.paddle_provider import PaddleProvider
from app.ocr.preprocess import normalize_document_to_jpeg
from app.scoring import calc_combination_score, calc_subject_averages, get_probability_label
from app.services.alerts import compute_image_phash, recompute_profile_alerts

TEST_NEW_24_DIR = Path(__file__).resolve().parents[1] / "seed_images_24_new"

# 16 học sinh gom đủ 24 ảnh test mới (3 bộ đủ 3 lớp = 9 ảnh + 2 bộ 2 lớp = 4 ảnh + 11 bộ 1 lớp = 11 ảnh -> 24 ảnh)
NEW_24_STUDENTS = [
    {
        "profile_code": "MDA26-490001",
        "email": "my.th.v2@mda.edu.vn",
        "full_name": "Tạ Huyền My",
        "gender": "Nữ",
        "dob": "2008-05-12",
        "cccd": "001308049001",
        "phone": "0988490001",
        "area": "KV2",
        "group": "NONE",
        "hs_code": "01012",
        "hs_name": "THPT Nguyễn Gia Thiều - Hà Nội",
        "status": "SUBMITTED",
        "step": 2,
        "files": {
            10: "t24_TaHuyenMy_10XH3.jpg",
            11: "t24_TaHuyenMy_11XH.jpg",
            12: "t24_TaHuyenMy_12XH3.jpg",
        },
        "wishes": [("7340101", "D01"), ("7340201", "D01")],
    },
    {
        "profile_code": "MDA26-490002",
        "email": "thinh.dq.v2@mda.edu.vn",
        "full_name": "Đỗ Quốc Thịnh",
        "gender": "Nam",
        "dob": "2008-08-19",
        "cccd": "001208049002",
        "phone": "0988490002",
        "area": "KV2-NT",
        "group": "NONE",
        "hs_code": "34001",
        "hs_name": "THPT Chuyên Thái Bình",
        "status": "SUBMITTED",
        "step": 2,
        "files": {
            10: "t24_DoQuocThinh_10A1.jpg",
            11: "t24_DoQuocThinh_11A1.jpg",
            12: "t24_DoQuocThinh_12A5.jpg",
        },
        "wishes": [("7480201", "A00"), ("7480201TL", "A01")],
    },
    {
        "profile_code": "MDA26-490003",
        "email": "phuc.th.v2@mda.edu.vn",
        "full_name": "Trần Hải Phúc",
        "gender": "Nam",
        "dob": "2008-02-24",
        "cccd": "038208049003",
        "phone": "0988490003",
        "area": "KV2-NT",
        "group": "NONE",
        "hs_code": "38001",
        "hs_name": "THPT Hàm Rồng - Thanh Hóa",
        "status": "SUBMITTED",
        "step": 2,
        "files": {
            10: "t24_THP10.jpg",
            11: "t24_THP11.jpg",
            12: "t24_THP12.jpg",
        },
        "wishes": [("7520201", "A00"), ("7520216TL", "A01")],
    },
    {
        "profile_code": "MDA26-490004",
        "email": "manh.nv.v2@mda.edu.vn",
        "full_name": "Nguyễn Văn Mạnh",
        "gender": "Nam",
        "dob": "2008-04-11",
        "cccd": "001208049004",
        "phone": "0988490004",
        "area": "KV2",
        "group": "NONE",
        "hs_code": "01025",
        "hs_name": "THPT Chu Văn An - Hà Nội",
        "status": "SUBMITTED",
        "step": 2,
        "files": {
            11: "t24_6f9d65c7387bb825e16a.jpg",
            12: "t24_67a78cebd15751090846.jpg",
        },
        "wishes": [("7480201", "A01"), ("7340101", "D01")],
    },
    {
        "profile_code": "MDA26-490005",
        "email": "thuy.dtp.v2@mda.edu.vn",
        "full_name": "Đồng Thị Phương Thúy",
        "gender": "Nữ",
        "dob": "2008-09-03",
        "cccd": "024308049005",
        "phone": "0988490005",
        "area": "KV2-NT",
        "group": "NONE",
        "hs_code": "24001",
        "hs_name": "THPT Ngô Sĩ Liên - Bắc Giang",
        "status": "SUBMITTED",
        "step": 2,
        "files": {
            11: "t24_DongThiPhuongThuy_11A2_2022-2023.png",
            12: "t24_DongThiPhuongThuy_12A2_2023-2024.png",
        },
        "wishes": [("7340301", "D01"), ("7340201", "A01")],
    },
    {
        "profile_code": "MDA26-490006",
        "email": "quan.pa.v2@mda.edu.vn",
        "full_name": "Phạm Anh Quân",
        "gender": "Nam",
        "dob": "2008-06-15",
        "cccd": "030208049006",
        "phone": "0988490006",
        "area": "KV2-NT",
        "group": "NONE",
        "hs_code": "30005",
        "hs_name": "THPT Nguyễn Trãi - Hải Dương",
        "status": "SUBMITTED",
        "step": 2,
        "files": {12: "t24_chu_tay.jpg"},
        "wishes": [("7480201", "A00")],
    },
    {
        "profile_code": "MDA26-490007",
        "email": "khanh.np.v2@mda.edu.vn",
        "full_name": "Nguyễn Phương Khánh",
        "gender": "Nữ",
        "dob": "2008-07-08",
        "cccd": "040308049007",
        "phone": "0988490007",
        "area": "KV2-NT",
        "group": "NONE",
        "hs_code": "40002",
        "hs_name": "THPT Huỳnh Thúc Kháng - Nghệ An",
        "status": "SUBMITTED",
        "step": 2,
        "files": {12: "t24_07b716da4b66cb389277.jpg"},
        "wishes": [("7340101", "D01")],
    },
    {
        "profile_code": "MDA26-490008",
        "email": "phuc.ltn.v2@mda.edu.vn",
        "full_name": "Lê Trần Ngọc Phúc",
        "gender": "Nam",
        "dob": "2008-11-20",
        "cccd": "051208049008",
        "phone": "0988490008",
        "area": "KV2",
        "group": "NONE",
        "hs_code": "51001",
        "hs_name": "THPT Trần Quốc Tuấn - Quảng Ngãi",
        "status": "SUBMITTED",
        "step": 2,
        "files": {10: "t24_db9eef9db221327f6b30.jpg"},
        "wishes": [("7520601TL", "A00")],
    },
    {
        "profile_code": "MDA26-490009",
        "email": "dat.tq.v2@mda.edu.vn",
        "full_name": "Tạ Quang Đạt",
        "gender": "Nam",
        "dob": "2008-03-27",
        "cccd": "001208049009",
        "phone": "0988490009",
        "area": "KV3",
        "group": "NONE",
        "hs_code": "01031",
        "hs_name": "THPT Xuân Đỉnh - Hà Nội",
        "status": "SUBMITTED",
        "step": 2,
        "files": {12: "t24_tqd.jpg"},
        "wishes": [("7480206", "A01")],
    },
    {
        "profile_code": "MDA26-490010",
        "email": "tan.nn.v2@mda.edu.vn",
        "full_name": "Nguyễn Ngọc Tân",
        "gender": "Nam",
        "dob": "2008-01-14",
        "cccd": "036208049010",
        "phone": "0988490010",
        "area": "KV2",
        "group": "NONE",
        "hs_code": "36001",
        "hs_name": "THPT Chuyên Lê Hồng Phong - Nam Định",
        "status": "SUBMITTED",
        "step": 2,
        "files": {12: "t24_12_toan.jpg"},
        "wishes": [("7480201", "A00")],
    },
    {
        "profile_code": "MDA26-490011",
        "email": "ngoc.nhb.v2@mda.edu.vn",
        "full_name": "Nguyễn Hoàng Bảo Ngọc",
        "gender": "Nữ",
        "dob": "2008-10-05",
        "cccd": "074308049011",
        "phone": "0988490011",
        "area": "KV2",
        "group": "NONE",
        "hs_code": "74001",
        "hs_name": "THPT Chuyên Hùng Vương - Bình Dương",
        "status": "SUBMITTED",
        "step": 2,
        "files": {11: "t24_Lop_11A1.jpg"},
        "wishes": [("7340201", "D01")],
    },
    {
        "profile_code": "MDA26-490012",
        "email": "minh.pt.v2@mda.edu.vn",
        "full_name": "Phạm Thị Minh",
        "gender": "Nữ",
        "dob": "2008-04-30",
        "cccd": "022308049012",
        "phone": "0988490012",
        "area": "KV2",
        "group": "NONE",
        "hs_code": "22002",
        "hs_name": "THPT Uông Bí - Quảng Ninh",
        "status": "SUBMITTED",
        "step": 2,
        "files": {12: "t24_PhamThiMinh_12A7.jpg"},
        "wishes": [("7340301", "D01")],
    },
    {
        "profile_code": "MDA26-490013",
        "email": "quan.lvm.v2@mda.edu.vn",
        "full_name": "Lê Văn Minh Quân",
        "gender": "Nam",
        "dob": "2008-06-09",
        "cccd": "066208049013",
        "phone": "0988490013",
        "area": "KV1",
        "group": "NONE",
        "hs_code": "66001",
        "hs_name": "THPT Buôn Ma Thuột - Đắk Lắk",
        "status": "SUBMITTED",
        "step": 2,
        "files": {12: "t24_LeVanMinhQuan_12A4_Trang1.jpg"},
        "wishes": [("7520201", "A00")],
    },
    {
        "profile_code": "MDA26-490014",
        "email": "duyen.ltn.v2@mda.edu.vn",
        "full_name": "Lê Trần Ngọc Duyên",
        "gender": "Nữ",
        "dob": "2008-12-01",
        "cccd": "051308049014",
        "phone": "0988490014",
        "area": "KV2",
        "group": "NONE",
        "hs_code": "51002",
        "hs_name": "THPT Chuyên Lê Khiết - Quảng Ngãi",
        "status": "SUBMITTED",
        "step": 2,
        "files": {10: "t24_LeTranNgocDuyen_10A2_2022-2023.png"},
        "wishes": [("7810105", "D01")],
    },
    {
        "profile_code": "MDA26-490015",
        "email": "trinh.ntn.v2@mda.edu.vn",
        "full_name": "Nguyễn Thị Ngọc Trinh",
        "gender": "Nữ",
        "dob": "2008-02-17",
        "cccd": "074308049015",
        "phone": "0988490015",
        "area": "KV2",
        "group": "NONE",
        "hs_code": "74002",
        "hs_name": "THPT Võ Minh Đức - Bình Dương",
        "status": "SUBMITTED",
        "step": 2,
        "files": {10: "t24_620446271b9b9bc5c28a.jpg"},
        "wishes": [("7340101", "D01")],
    },
    {
        "profile_code": "MDA26-490016",
        "email": "hoang.nv.v2@mda.edu.vn",
        "full_name": "Nguyễn Văn Hoàng",
        "gender": "Nam",
        "dob": "2008-09-18",
        "cccd": "001208049016",
        "phone": "0988490016",
        "area": "KV3",
        "group": "NONE",
        "hs_code": "01018",
        "hs_name": "THPT Việt Đức - Hà Nội",
        "status": "SUBMITTED",
        "step": 2,
        "files": {12: "t24_dep_12A4.jpg"},
        "wishes": [("7580204", "A01")],
    },
]


async def deploy_24_new_test_profiles() -> None:
    if not TEST_NEW_24_DIR.exists():
        raise FileNotFoundError(f"Không tìm thấy thư mục ảnh test mới: {TEST_NEW_24_DIR}")

    provider = PaddleProvider()
    pw_hash = hash_password(settings.SEED_DEFAULT_PASSWORD)

    async with AsyncSessionLocal() as db:
        rnd = (
            await db.execute(select(AdmissionRound).where(AdmissionRound.code == "DOT1_2026"))
        ).scalar_one()
        cand_role = (await db.execute(select(Role).where(Role.code == "CANDIDATE"))).scalar_one()
        majors_res = (await db.execute(select(Major))).scalars().all()
        major_map = {m.code: m for m in majors_res}
        combos_res = (await db.execute(select(SubjectCombination))).scalars().all()
        cmap = {c.code: c.subject_codes for c in combos_res}

        total_imgs = 0
        for idx, spec in enumerate(NEW_24_STUDENTS):
            # CHỈ cập nhật lại đúng mã hồ sơ MDA26-4900xx nếu đã từng chạy script này trước đó;
            # KHÔNG BAO GIỜ chạm vào các hồ sơ cũ hoặc hồ sơ người dùng thật!
            existing_prof = (
                await db.execute(
                    select(AdmissionProfile).where(AdmissionProfile.profile_code == spec["profile_code"])
                )
            ).scalar_one_or_none()
            if existing_prof is not None:
                await db.delete(existing_prof)
                await db.flush()

            user = (
                await db.execute(select(User).where(User.email == spec["email"]))
            ).scalar_one_or_none()
            if not user:
                user = User(
                    email=spec["email"],
                    phone=encrypt_pii(spec["phone"]),
                    phone_hash=hash_lookup(spec["phone"]),
                    full_name=spec["full_name"],
                    full_name_unaccent=remove_accents(spec["full_name"]),
                    password_hash=pw_hash,
                    is_active=True,
                )
                db.add(user)
                await db.flush()
                db.add(UserRole(user_id=user.id, role_id=cand_role.id))
            else:
                user.full_name = spec["full_name"]
                user.full_name_unaccent = remove_accents(spec["full_name"])

            prof = AdmissionProfile(
                user_id=user.id,
                round_id=rnd.id,
                profile_code=spec["profile_code"],
                full_name=spec["full_name"],
                full_name_unaccent=remove_accents(spec["full_name"]),
                dob=spec["dob"],
                gender=spec["gender"],
                cccd_encrypted=encrypt_pii(spec["cccd"]),
                cccd_hash=hash_lookup(spec["cccd"]),
                ethnicity="Kinh",
                phone_encrypted=encrypt_pii(spec["phone"]),
                parent_phone_encrypted=encrypt_pii("0912888999"),
                email=spec["email"],
                province_code=spec["hs_code"][:2],
                province_name="Thành phố Hà Nội" if spec["hs_code"].startswith("01") else "Tỉnh / Thành phố",
                commune_code="01001",
                commune_name="Phường Đức Thắng",
                address_detail="Khu phố 1",
                high_school_10_code=spec["hs_code"],
                high_school_10_name=spec["hs_name"],
                high_school_11_code=spec["hs_code"],
                high_school_11_name=spec["hs_name"],
                high_school_12_code=spec["hs_code"],
                high_school_12_name=spec["hs_name"],
                priority_area=spec["area"],
                priority_group=spec["group"],
                graduation_year=2026,
                conduct_10="Tốt",
                conduct_11="Tốt",
                conduct_12="Tốt",
                status=spec["status"],
                current_step=spec["step"],
                declaration_accepted=True,
                submitted_at=datetime.now(timezone.utc) - timedelta(hours=idx + 1),
            )
            db.add(prof)
            await db.flush()

            scores_by_grade: dict[int, dict[str, float]] = {10: {}, 11: {}, 12: {}}
            for grade, fname in sorted(spec["files"].items()):
                img_path = TEST_NEW_24_DIR / fname
                if not img_path.exists():
                    raise FileNotFoundError(f"Thiếu file ảnh: {img_path}")
                jpg_bytes = normalize_document_to_jpeg(img_path.read_bytes())
                obj_key = f"real49/{spec['profile_code']}/lop{grade}_{fname}"
                storage_service.put_bytes(obj_key, jpg_bytes, content_type="image/jpeg")

                ocr_res = provider.extract(jpg_bytes, hint_name=spec["full_name"], hint_grade=grade)
                total_imgs += 1

                doc = TranscriptDocument(
                    profile_id=prof.id,
                    grade_level=grade,
                    object_key=obj_key,
                    phash=compute_image_phash(jpg_bytes),
                    ocr_student_name=ocr_res.student_name,
                    ocr_class_name=ocr_res.class_name,
                    ocr_grade_level=ocr_res.grade_level,
                    boxes_json=[b.model_dump() for b in ocr_res.boxes],
                    name_bbox=ocr_res.student_name_bbox,
                    class_bbox=ocr_res.class_bbox,
                    model_version=ocr_res.model_version,
                    manual_entry=False,
                )
                db.add(doc)
                await db.flush()

                db.add(
                    OcrJob(
                        document_id=doc.id,
                        status="done",
                        model_version=ocr_res.model_version,
                        elapsed_ms=ocr_res.elapsed_ms,
                        finished_at=datetime.now(timezone.utc),
                    )
                )

                for s in ocr_res.subjects:
                    db.add(
                        TranscriptScore(
                            profile_id=prof.id,
                            document_id=doc.id,
                            grade_level=grade,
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
                    if s.cn is not None:
                        scores_by_grade[grade][s.code] = s.cn

                print(
                    f"  [{total_imgs:02d}/24] {spec['profile_code']} ({spec['full_name']}) - Lớp {grade} ({fname}): "
                    f"{len(ocr_res.subjects)} môn, {ocr_res.elapsed_ms} ms",
                    flush=True,
                )

            avgs = calc_subject_averages(scores_by_grade)
            for w_idx, (mcode, ccode) in enumerate(spec["wishes"], start=1):
                res_c = calc_combination_score(
                    ccode,
                    avgs,
                    spec["area"],
                    spec["group"],
                    "Tốt",
                    "Tốt",
                    "Tốt",
                    combinations_map=cmap,
                )
                m = major_map.get(mcode)
                bench = m.benchmark_ref if m else 20.0
                if res_c:
                    db.add(
                        ApplicationWish(
                            profile_id=prof.id,
                            priority_order=w_idx,
                            major_code=mcode,
                            combo_code=ccode,
                            three_subject_score=res_c.three_subject_score,
                            priority_score=res_c.priority_score,
                            total_score=res_c.total_score,
                            math_avg=res_c.math_avg,
                            is_eligible=res_c.is_eligible,
                            probability_label=get_probability_label(
                                res_c.total_score, bench, res_c.is_eligible
                            ),
                        )
                    )
                else:
                    db.add(
                        ApplicationWish(
                            profile_id=prof.id,
                            priority_order=w_idx,
                            major_code=mcode,
                            combo_code=ccode,
                        )
                    )

            await db.flush()
            await recompute_profile_alerts(db, prof)

        await db.commit()
        print(f"DEPLOYED_NEW_{total_imgs}_IMAGES_INTO_{len(NEW_24_STUDENTS)}_PROFILES_SAFELY_OK")


if __name__ == "__main__":
    asyncio.run(deploy_24_new_test_profiles())
