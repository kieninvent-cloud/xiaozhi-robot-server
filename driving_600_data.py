"""
Kho dữ liệu Lý thuyết Sát hạch Lái xe Việt Nam (Bộ 600 câu hỏi GPLX & Luật TTATGTĐB).
Bao gồm:
- Cấu trúc đề thi chuẩn cho các hạng A1, A2, A, B1, B2, B, C1, C, D, E
- Quy tắc giải nhanh bằng giọng nói (Nồng độ cồn, Tốc độ, Khoảng cách an toàn, 5 bước Sa hình, 5 nhóm Biển báo)
- Đầy đủ 60 câu điểm liệt (critical=True) + các câu hỏi thực tế thuộc đủ 9 chuyên đề
  (có mô tả bằng lời rõ ràng cho Biển báo & Sa hình để Robot AI đọc/hỏi qua giọng nói).
"""

import re
from typing import Any

CATEGORIES: dict[str, str] = {
    "rule": "Khái niệm & Quy tắc giao thông",
    "speed": "Tốc độ & Khoảng cách an toàn",
    "alcohol": "Nồng độ cồn & Chất kích thích",
    "transport": "Nghiệp vụ vận tải",
    "ethics": "Văn hóa & Đạo đức lái xe",
    "technique": "Kỹ thuật lái xe",
    "structure": "Cấu tạo & Sửa chữa xe",
    "sign": "Hệ thống biển báo đường bộ",
    "sahinh": "Giải thế sa hình",
}

EXAM_STRUCTURES: dict[str, dict[str, Any]] = {
    "A1": {
        "name": "Hạng A1 (Xe mô tô hai bánh đến 125cc / 175cc)",
        "total": 25,
        "pass_score": 21,
        "minutes": 19,
        "bank_size": 200,
        "critical_in_exam": 1,
        "note": "Đạt từ 21/25 câu và KHÔNG được sai câu điểm liệt.",
    },
    "A2": {
        "name": "Hạng A2 / A (Xe mô tô trên 175cc / phân khối lớn)",
        "total": 25,
        "pass_score": 23,
        "minutes": 19,
        "bank_size": 450,
        "critical_in_exam": 1,
        "note": "Đạt từ 23/25 câu và KHÔNG được sai câu điểm liệt.",
    },
    "A": {
        "name": "Hạng A (Xe mô tô trên 125cc theo Luật 2024)",
        "total": 25,
        "pass_score": 23,
        "minutes": 19,
        "bank_size": 250,
        "critical_in_exam": 1,
        "note": "Đạt từ 23/25 câu và KHÔNG được sai câu điểm liệt.",
    },
    "B1": {
        "name": "Hạng B1 (Ô tô số tự động đến 9 chỗ / tải dưới 3,5 tấn)",
        "total": 30,
        "pass_score": 27,
        "minutes": 20,
        "bank_size": 600,
        "critical_in_exam": 1,
        "note": "Đạt từ 27/30 câu và KHÔNG được sai câu điểm liệt.",
    },
    "B2": {
        "name": "Hạng B2 (Ô tô số sàn & tự động đến 9 chỗ / tải dưới 3,5 tấn)",
        "total": 35,
        "pass_score": 32,
        "minutes": 22,
        "bank_size": 600,
        "critical_in_exam": 1,
        "note": "Đạt từ 32/35 câu và KHÔNG được sai câu điểm liệt.",
    },
    "B": {
        "name": "Hạng B (Ô tô chở người đến 8 chỗ / tải đến 3,5 tấn theo Luật 2024)",
        "total": 35,
        "pass_score": 32,
        "minutes": 22,
        "bank_size": 600,
        "critical_in_exam": 1,
        "note": "Đạt từ 32/35 câu và KHÔNG được sai câu điểm liệt.",
    },
    "C1": {
        "name": "Hạng C1 (Xe tải từ trên 3,5 tấn đến 7,5 tấn)",
        "total": 40,
        "pass_score": 36,
        "minutes": 24,
        "bank_size": 600,
        "critical_in_exam": 1,
        "note": "Đạt từ 36/40 câu và KHÔNG được sai câu điểm liệt.",
    },
    "C": {
        "name": "Hạng C (Xe tải trên 3,5 tấn / trên 7,5 tấn)",
        "total": 40,
        "pass_score": 36,
        "minutes": 24,
        "bank_size": 600,
        "critical_in_exam": 1,
        "note": "Đạt từ 36/40 câu và KHÔNG được sai câu điểm liệt.",
    },
    "D": {
        "name": "Hạng D (Ô tô chở khách từ 10 đến 30 chỗ)",
        "total": 45,
        "pass_score": 41,
        "minutes": 26,
        "bank_size": 600,
        "critical_in_exam": 1,
        "note": "Đạt từ 41/45 câu và KHÔNG được sai câu điểm liệt.",
    },
    "E": {
        "name": "Hạng E (Ô tô chở khách trên 30 chỗ)",
        "total": 45,
        "pass_score": 41,
        "minutes": 26,
        "bank_size": 600,
        "critical_in_exam": 1,
        "note": "Đạt từ 41/45 câu và KHÔNG được sai câu điểm liệt.",
    },
}

QUICK_RULES: dict[str, str] = {
    "alcohol": (
        "Quy tắc Nồng độ cồn (Luật TTATGTĐB & Nghị định xử phạt): "
        "Người điều khiển ô tô, xe máy, xe máy chuyên dùng tham gia giao thông KHÔNG ĐƯỢC PHÉP có nồng độ cồn "
        "trong máu hoặc hơi thở (mức 0 tuyệt đối: 0 mg/lít khí thở, 0 mg/100ml máu). Cấm tuyệt đối chất ma túy."
    ),
    "speed": (
        "Quy tắc Tốc độ tối đa cho phép (Thông tư 31/2019 & Thông tư 38/2024):\n"
        "• Trong khu dân cư: Đường đôi có dải phân cách giữa hoặc đường 1 chiều có từ 2 làn xe cơ giới trở lên: 60 km/h. "
        "Đường 2 chiều hoặc đường 1 chiều 1 làn: 50 km/h.\n"
        "• Ngoài khu dân cư (xe con, tải <= 3,5 tấn, khách <= 29-30 chỗ): Đường đôi có dải phân cách: 90 km/h; "
        "đường 2 chiều không dải phân cách: 80 km/h.\n"
        "• Xe buýt, ô tô đầu kéo kéo sơ-mi rơ-moóc, mô tô, ô tô chuyên dùng ngoài khu dân cư: 80 km/h (đường đôi) / 70 km/h (không dải phân cách).\n"
        "• Xe máy chuyên dùng, xe gắn máy (kể cả xe máy điện): tối đa 40 km/h. Trên đường cao tốc thường tối đa 120 km/h, tối thiểu 60 km/h."
    ),
    "distance": (
        "Khoảng cách an toàn tối thiểu giữa hai xe khi đường khô ráo:\n"
        "• Tốc độ <= 60 km/h: giữ khoảng cách 35 mét.\n"
        "• Từ trên 60 đến 80 km/h: giữ khoảng cách 55 mét.\n"
        "• Từ trên 80 đến 100 km/h: giữ khoảng cách 70 mét.\n"
        "• Từ trên 100 đến 120 km/h: giữ khoảng cách 100 mét.\n"
        "Khi trời mưa, sương mù, đường trơn, đèo dốc phải giữ khoảng cách LỚN HƠN trị số ghi trên biển báo hoặc bảng trên."
    ),
    "sahinh": (
        "5 bước vàng giải mọi thế Sa hình (nhớ cụm 'Chớm - Ưu - Đường - Phải - Hướng'):\n"
        "1. Xe đã vào ngã tư (chớm qua vạch dừng vào giao lộ) được đi trước.\n"
        "2. Xe ưu tiên đi làm nhiệm vụ: thứ tự HỎA (Chữa cháy) -> QUÂN (Quân sự) -> CÔNG (Công an) -> THƯƠNG (Cứu thương).\n"
        "3. Đường ưu tiên: xe nằm trên đường có biển báo Đường ưu tiên đi trước.\n"
        "4. Quyền tay phải không vướng: nếu đồng cấp, xe nào bên phải không có xe khác thì đi trước (nếu vòng xuyến thì nhường bên trái).\n"
        "5. Hướng đi ưu tiên: Rẽ phải -> Đi thẳng -> Rẽ trái."
    ),
    "signs": (
        "Cách nhận diện nhanh 5 nhóm Biển báo hiệu đường bộ (QCVN 41):\n"
        "1. Biển báo CẤM: Hình tròn, viền đỏ, nền trắng (hoặc nền xanh cấm đỗ/dừng), hình vẽ đen.\n"
        "2. Biển báo NGUY HIỂM: Hình tam giác đều, viền đỏ, nền vàng, hình vẽ đen.\n"
        "3. Biển HIỆU LỆNH: Hình tròn, nền xanh lam, hình vẽ trắng (bắt buộc phải thi hành).\n"
        "4. Biển CHỈ DẪN: Hình vuông hoặc chữ nhật, nền xanh lam, hình vẽ/chữ trắng.\n"
        "5. Biển PHỤ: Hình chữ nhật hoặc vuông, viền đen, nền trắng, đặt dưới biển chính để thuyết minh."
    ),
    "priority": (
        "Thứ tự xe được quyền ưu tiên đi trước (từ cao xuống thấp): "
        "1. Xe chữa cháy đi làm nhiệm vụ -> 2. Xe quân sự, xe công an đi làm nhiệm vụ khẩn cấp, đoàn xe có xe cảnh sát dẫn đường -> "
        "3. Xe cứu thương đang thực hiện nhiệm vụ cấp cứu -> 4. Xe hộ đê, xe đi làm nhiệm vụ khắc phục sự cố thiên tai, dịch bệnh -> "
        "5. Đoàn xe tang."
    ),
}

_ALL_CLASSES: tuple[str, ...] = ("A1", "A2", "A", "B1", "B2", "B", "C1", "C", "D", "E")
_CAR_CLASSES: tuple[str, ...] = ("B1", "B2", "B", "C1", "C", "D", "E")
_MOTO_CLASSES: tuple[str, ...] = ("A1", "A2", "A")
_HEAVY_CLASSES: tuple[str, ...] = ("C1", "C", "D", "E")


def _q(
    qid: int,
    cat: str,
    critical: bool,
    classes: tuple[str, ...],
    q: str,
    opts: tuple[str, ...],
    ans: int,
    exp: str,
) -> dict[str, Any]:
    return {
        "id": qid,
        "cat": cat,
        "critical": critical,
        "classes": classes,
        "q": q,
        "opts": opts,
        "ans": ans,
        "exp": exp,
    }


QUESTIONS: list[dict[str, Any]] = [
    # =========================================================================
    # PHẦN 1: ĐẦY ĐỦ 60 CÂU ĐIỂM LIỆT (critical=True, IDs 1..60)
    # =========================================================================
    _q(
        1, "rule", True, _ALL_CLASSES,
        "Hành vi nào dưới đây bị nghiêm cấm khi tham gia giao thông đường bộ?",
        (
            "Đỗ xe trên đường phố.",
            "Sử dụng xe đạp đi trên các tuyến quốc lộ có tốc độ cao.",
            "Làm hỏng (cố ý) cọc tiêu, gương cầu, dải phân cách.",
            "Sử dụng còi và quay đầu xe trong khu dân cư.",
        ),
        2,
        "Cố ý làm hỏng công trình, thiết bị an toàn giao thông (cọc tiêu, gương cầu, dải phân cách) là hành vi bị nghiêm cấm.",
    ),
    _q(
        2, "rule", True, _ALL_CLASSES,
        "Hành vi đưa xe cơ giới, xe máy chuyên dùng không bảo đảm tiêu chuẩn an toàn kỹ thuật và bảo vệ môi trường vào tham gia giao thông đường bộ có bị nghiêm cấm hay không?",
        (
            "Không nghiêm cấm.",
            "Bị nghiêm cấm.",
            "Bị nghiêm cấm tùy theo các tuyến đường.",
            "Bị nghiêm cấm tùy theo loại xe.",
        ),
        1,
        "Nghiêm cấm tuyệt đối việc đưa xe không bảo đảm tiêu chuẩn an toàn kỹ thuật và bảo vệ môi trường ra đường.",
    ),
    _q(
        3, "ethics", True, _ALL_CLASSES,
        "Cuộc đua xe chỉ được thực hiện khi nào?",
        (
            "Diễn ra trên đường phố không có người qua lại.",
            "Được người dân ủng hộ.",
            "Được cơ quan có thẩm quyền cấp phép.",
        ),
        2,
        "Đua xe trái phép bị nghiêm cấm; chỉ được tổ chức đua xe khi được cơ quan nhà nước có thẩm quyền cấp phép.",
    ),
    _q(
        4, "alcohol", True, _ALL_CLASSES,
        "Người điều khiển phương tiện giao thông đường bộ mà trong cơ thể có chất ma túy có bị nghiêm cấm hay không?",
        (
            "Bị nghiêm cấm.",
            "Không bị nghiêm cấm.",
            "Không bị nghiêm cấm, nếu có chất ma túy ở mức nhẹ có thể điều khiển xe tham gia giao thông.",
        ),
        0,
        "Nghiêm cấm tuyệt đối người điều khiển phương tiện giao thông mà trong cơ thể có chất ma túy.",
    ),
    _q(
        5, "alcohol", True, _ALL_CLASSES,
        "Theo Luật Giao thông đường bộ và Luật Phòng chống tác hại rượu bia, người điều khiển xe ô tô, xe mô tô, xe gắn máy trên đường mà trong máu hoặc hơi thở có nồng độ cồn có bị nghiêm cấm không?",
        (
            "Bị nghiêm cấm.",
            "Không bị nghiêm cấm nếu uống ít và còn tỉnh táo.",
            "Chỉ cấm đối với ô tô khách và xe tải nặng.",
        ),
        0,
        "Nồng độ cồn bằng 0 tuyệt đối đối với tất cả người điều khiển ô tô, mô tô, xe gắn máy tham gia giao thông.",
    ),
    _q(
        6, "rule", True, _ALL_CLASSES,
        "Hành vi giao xe cơ giới, xe máy chuyên dùng cho người không đủ điều kiện để điều khiển xe tham gia giao thông có bị nghiêm cấm hay không?",
        (
            "Không bị nghiêm cấm.",
            "Bị nghiêm cấm.",
            "Chỉ cấm đối với ô tô kinh doanh vận tải.",
        ),
        1,
        "Giao xe cho người không đủ điều kiện (chưa đủ tuổi, không có GPLX phù hợp...) là hành vi bị nghiêm cấm.",
    ),
    _q(
        7, "rule", True, _ALL_CLASSES,
        "Hành vi điều khiển xe cơ giới chạy quá tốc độ quy định, giành đường, vượt ẩu có bị nghiêm cấm hay không?",
        (
            "Bị nghiêm cấm tùy từng trường hợp.",
            "Không bị nghiêm cấm.",
            "Bị nghiêm cấm.",
        ),
        2,
        "Chạy quá tốc độ, giành đường, vượt ẩu gây nguy hiểm cao cho xã hội nên bị nghiêm cấm.",
    ),
    _q(
        8, "rule", True, _ALL_CLASSES,
        "Khi lái xe trong khu đô thị và đông dân cư (trừ các khu vực có biển cấm sử dụng còi), người lái xe được sử dụng còi như thế nào?",
        (
            "Từ 22 giờ đến 5 giờ sáng hôm sau.",
            "Từ 5 giờ sáng đến 22 giờ tối.",
            "Từ 23 giờ đến 5 giờ sáng hôm sau.",
            "Từ 6 giờ sáng đến 20 giờ tối.",
        ),
        1,
        "Chỉ được dùng còi từ 5h sáng đến 22h tối trong khu đô thị và đông dân cư (từ 22h đến 5h phải dùng đèn báo hiệu).",
    ),
    _q(
        9, "rule", True, _ALL_CLASSES,
        "Người lái xe sử dụng đèn như thế nào khi lái xe trong khu đô thị và đông dân cư vào ban đêm?",
        (
            "Bất cứ đèn nào miễn là mắt nhìn rõ phía trước.",
            "Chỉ bật đèn chiếu xa (đèn pha).",
            "Đèn chiếu xa (đèn pha) khi đường vắng, đèn chiếu gần (đèn cốt) khi có xe đi ngược chiều.",
            "Chỉ bật đèn chiếu gần (đèn cốt).",
        ),
        3,
        "Trong khu đô thị, đông dân cư ban đêm chỉ được sử dụng đèn chiếu gần (đèn cốt) để tránh làm chói mắt người khác.",
    ),
    _q(
        10, "rule", True, _ALL_CLASSES,
        "Hành vi lắp đặt, sử dụng còi, đèn không đúng thiết kế của nhà sản xuất đối với từng loại xe cơ giới có được phép hay không?",
        (
            "Được phép.",
            "Không được phép.",
            "Được phép tùy từng trường hợp.",
        ),
        1,
        "Nghiêm cấm lắp đặt, sử dụng còi, đèn không đúng thiết kế của nhà sản xuất (độ đèn pha siêu sáng, còi hơi sai quy định).",
    ),
    _q(
        11, "rule", True, _ALL_CLASSES,
        "Khi đi trên đường bộ, sử dụng xe mô tô để kéo hoặc đẩy xe khác bị hỏng có được phép không?",
        (
            "Được phép nếu dùng dây cáp chắc chắn.",
            "Chỉ được phép trên đường vắng.",
            "Không được phép (bị nghiêm cấm).",
        ),
        2,
        "Người điều khiển xe mô tô, xe gắn máy không được phép kéo, đẩy xe khác hoặc vật khác.",
    ),
    _q(
        12, "rule", True, _ALL_CLASSES,
        "Việc sản xuất, mua bán, sử dụng biển số xe cơ giới, xe máy chuyên dùng được quy định như thế nào?",
        (
            "Được phép sản xuất, sử dụng khi bị mất biển số.",
            "Nghiêm cấm sản xuất, mua bán, sử dụng trái phép.",
            "Được phép mua bán, sử dụng biển số theo sở thích.",
        ),
        1,
        "Nghiêm cấm hành vi sản xuất, mua bán, sử dụng biển số xe cơ giới trái phép hoặc làm giả/che lấp biển số.",
    ),
    _q(
        13, "rule", True, _ALL_CLASSES,
        "Người lái xe không được vượt xe khác khi gặp trường hợp nào dưới đây?",
        (
            "Trên cầu hẹp có một làn xe; nơi đường giao nhau, đường bộ giao nhau cùng mức với đường sắt; xe được quyền ưu tiên đang phát tín hiệu ưu tiên đi làm nhiệm vụ.",
            "Trên cầu có từ 2 làn xe trở lên; nơi đường bộ giao nhau không cùng mức với đường sắt.",
            "Trên đường hai chiều có vạch nét đứt và tầm nhìn thông thoáng.",
        ),
        0,
        "Không được vượt trên cầu hẹp có 1 làn xe, nơi giao nhau, đường sắt cắt ngang, điều kiện thời tiết/đường không bảo đảm hoặc khi gặp xe ưu tiên đang làm nhiệm vụ.",
    ),
    _q(
        14, "rule", True, _ALL_CLASSES,
        "Ở phần đường dành cho người đi bộ qua đường, trên cầu, đầu cầu, đường cao tốc, đường hẹp, đường dốc, tại nơi đường bộ giao nhau cùng mức với đường sắt, có được quay đầu xe hay không?",
        (
            "Được phép quay đầu nếu thấy an toàn.",
            "Không được phép.",
            "Chỉ được phép quay đầu đối với xe máy.",
        ),
        1,
        "Cấm quay đầu xe tại phần đường người đi bộ qua đường, trên cầu, đầu cầu, gầm cầu vượt, ngầm, trong hầm, đường cao tốc, đường hẹp, đường dốc, giao cắt đường sắt.",
    ),
    _q(
        15, "rule", True, _ALL_CLASSES,
        "Người lái xe có được phép lùi xe ở đường một chiều, khu vực cấm dừng, trên phần đường dành cho người đi bộ qua đường, nơi đường bộ giao nhau, đường bộ giao nhau cùng mức với đường sắt hay không?",
        (
            "Được phép lùi nếu có người xi-nhan phía sau.",
            "Không được phép.",
            "Chỉ được phép lùi ở đường một chiều vào ban đêm.",
        ),
        1,
        "Cấm lùi xe ở khu vực cấm dừng, phần đường người đi bộ qua đường, nơi đường bộ giao nhau, đường bộ giao nhau cùng mức với đường sắt, nơi tầm nhìn bị che khuất, trong hầm, trên đường cao tốc.",
    ),
    _q(
        16, "rule", True, _ALL_CLASSES,
        "Bạn đang lái xe phía trước có một xe cảnh sát giao thông không phát tín hiệu ưu tiên bạn có được phép vượt hay không?",
        (
            "Không được vượt.",
            "Được vượt khi đang ở trên cầu.",
            "Được phép vượt ở nơi có đường giao nhau.",
            "Được vượt khi đảm bảo an toàn.",
        ),
        3,
        "Xe ưu tiên KHÔNG phát tín hiệu ưu tiên đi làm nhiệm vụ thì được vượt khi đảm bảo an toàn theo quy định.",
    ),
    _q(
        17, "rule", True, _ALL_CLASSES,
        "Bạn đang lái xe phía trước có một xe cứu thương đang phát tín hiệu ưu tiên bạn có được phép vượt hay không?",
        (
            "Không được vượt.",
            "Được vượt khi đang đi trên cầu.",
            "Được phép vượt khi đi qua nơi giao nhau có ít phương tiện.",
            "Được vượt khi đảm bảo an toàn.",
        ),
        0,
        "Cấm vượt xe được quyền ưu tiên đang phát tín hiệu ưu tiên đi làm nhiệm vụ.",
    ),
    _q(
        18, "rule", True, _ALL_CLASSES,
        "Khi điều khiển xe chạy trên đường biết có xe sau xin vượt nếu đủ điều kiện an toàn người lái xe phải làm gì?",
        (
            "Tăng tốc độ và ra hiệu cho xe sau vượt, không được gây trở ngại.",
            "Người điều khiển phương tiện phía trước phải giảm tốc độ, đi sát về bên phải của phần đường xe chạy cho đến khi xe sau đã vượt qua, không được gây trở ngại.",
            "Cho xe tránh về bên trái mình và ra hiệu cho xe sau vượt.",
        ),
        1,
        "Phải giảm tốc độ, đi sát về bên phải phần đường xe chạy và không được gây trở ngại cho xe xin vượt.",
    ),
    _q(
        19, "rule", True, _ALL_CLASSES,
        "Người điều khiển xe mô tô hai bánh, xe gắn máy có được phép sử dụng xe để kéo hoặc đẩy các phương tiện khác khi tham gia giao thông không?",
        (
            "Được phép.",
            "Nếu phương tiện được kéo, đẩy có khối lượng nhỏ hơn thì được phép.",
            "Tùy trường hợp.",
            "Không được phép.",
        ),
        3,
        "Cấm người đi mô tô, xe gắn máy kéo, đẩy xe khác, vật khác hoặc mang vác vật cồng kềnh.",
    ),
    _q(
        20, "rule", True, _ALL_CLASSES,
        "Khi điều khiển xe mô tô hai bánh, xe mô tô ba bánh, xe gắn máy, những hành vi buông cả hai tay; sử dụng xe để kéo, đẩy xe khác, vật khác; sử dụng chân chống quệt xuống đường khi xe đang chạy có được phép hay không?",
        (
            "Được phép.",
            "Tùy trường hợp.",
            "Không được phép.",
        ),
        2,
        "Tất cả các hành vi buông cả hai tay, lạng lách, kéo đẩy, quệt chân chống xuống đường đều bị nghiêm cấm.",
    ),
    _q(
        21, "rule", True, _MOTO_CLASSES,
        "Người ngồi trên xe mô tô 2 bánh, 3 bánh, xe gắn máy khi tham gia giao thông có được mang, vác vật cồng kềnh hay không?",
        (
            "Được mang, vác tùy trường hợp cụ thể.",
            "Không được mang, vác.",
            "Được mang, vác nhưng phải đảm bảo an toàn.",
            "Được mang, vác tùy theo sức khỏe.",
        ),
        1,
        "Người điều khiển và người ngồi trên mô tô, xe gắn máy không được mang, vác vật cồng kềnh.",
    ),
    _q(
        22, "rule", True, _MOTO_CLASSES,
        "Người ngồi trên xe mô tô hai bánh, xe mô tô ba bánh, xe gắn máy khi tham gia giao thông có được bám, kéo hoặc đẩy các phương tiện khác không?",
        (
            "Được phép.",
            "Được bám trong trường hợp phương tiện của mình bị hỏng.",
            "Được kéo, đẩy trong trường hợp phương tiện khác bị hỏng.",
            "Không được phép.",
        ),
        3,
        "Không được bám, kéo hoặc đẩy các phương tiện khác khi ngồi trên mô tô, xe gắn máy.",
    ),
    _q(
        23, "rule", True, _MOTO_CLASSES,
        "Người ngồi trên xe mô tô hai bánh, xe mô tô ba bánh, xe gắn máy khi tham gia giao thông có được sử dụng ô (dù) khi trời mưa hay không?",
        (
            "Được sử dụng.",
            "Chỉ người ngồi sau được sử dụng.",
            "Không được sử dụng.",
            "Được sử dụng nếu không có áo mưa.",
        ),
        2,
        "Người điều khiển và người ngồi trên xe mô tô, xe gắn máy không được sử dụng ô (dù).",
    ),
    _q(
        24, "rule", True, _ALL_CLASSES,
        "Khi đang lên dốc người ngồi trên xe mô tô có được phép kéo theo người đang điều khiển xe đạp hay không?",
        (
            "Chỉ được phép nếu cả hai đội mũ bảo hiểm.",
            "Không được phép.",
            "Được phép tùy trường hợp.",
            "Chỉ được phép khi người đi xe đạp đã quá mệt.",
        ),
        1,
        "Tuyệt đối không được kéo theo người hoặc phương tiện khác khi điều khiển xe mô tô.",
    ),
    _q(
        25, "rule", True, _ALL_CLASSES,
        "Hành vi sử dụng xe mô tô để kéo, đẩy xe mô tô khác bị hết xăng đến trạm mua xăng có được phép hay không?",
        (
            "Chỉ được kéo nếu đã nhìn thấy trạm xăng.",
            "Chỉ được thực hiện trên đường vắng.",
            "Không được phép.",
        ),
        2,
        "Dù xe hết xăng cũng không được dùng xe mô tô khác để kéo hoặc đẩy trên đường giao thông.",
    ),
    _q(
        26, "rule", True, _ALL_CLASSES,
        "Hành vi vận chuyển đồ vật cồng kềnh bằng xe mô tô, xe gắn máy khi tham gia giao thông có được phép hay không?",
        (
            "Không được vận chuyển.",
            "Chỉ được vận chuyển khi đã chằng buộc cẩn thận.",
            "Chỉ được vận chuyển vào ban đêm.",
        ),
        0,
        "Không được phép xếp hàng hóa vượt quá giới hạn quy định hoặc chở vật cồng kềnh trên xe mô tô, xe gắn máy.",
    ),
    _q(
        27, "rule", True, _ALL_CLASSES,
        "Người đủ bao nhiêu tuổi trở lên thì được điều khiển xe mô tô hai bánh, xe mô tô ba bánh có dung tích xi-lanh từ 50 cm3 trở lên và các loại xe có kết cấu tương tự; xe ô tô tải, máy kéo có trọng tải dưới 3.500 kg; xe ô tô chở người đến 9 chỗ ngồi?",
        (
            "16 tuổi.",
            "18 tuổi.",
            "17 tuổi.",
        ),
        1,
        "Đủ 18 tuổi trở lên mới được điều khiển mô tô từ 50 cm3 trở lên và ô tô hạng B1/B2/B.",
    ),
    _q(
        28, "rule", True, _ALL_CLASSES,
        "Người có giấy phép lái xe mô tô hạng A1 không được phép điều khiển loại xe nào dưới đây?",
        (
            "Xe mô tô có dung tích xi-lanh 125 cm3.",
            "Xe mô tô có dung tích xi-lanh từ 175 cm3 trở lên.",
            "Xe mô tô có dung tích xi-lanh 100 cm3.",
        ),
        1,
        "Hạng A1 cũ chỉ lái đến dưới 175 cm3 (Luật mới đến 125 cm3); không được lái mô tô phân khối lớn từ 175 cm3 trở lên.",
    ),
    _q(
        29, "rule", True, _ALL_CLASSES,
        "Tại nơi đường giao nhau có báo hiệu đi theo vòng xuyến, người điều khiển phương tiện phải nhường đường như thế nào?",
        (
            "Phải nhường đường cho xe đi bên phải.",
            "Xe báo hiệu xin đường trước xe đó được đi trước.",
            "Phải nhường đường cho xe đi bên trái.",
        ),
        2,
        "Có báo hiệu đi theo vòng xuyến phải nhường đường cho xe đi từ bên TRÁI (xe đang đi trong vòng xuyến).",
    ),
    _q(
        30, "rule", True, _ALL_CLASSES,
        "Trên đường có nhiều làn đường, khi điều khiển phương tiện ở tốc độ chậm bạn phải đi ở làn đường nào?",
        (
            "Đi ở làn bên phải trong cùng.",
            "Đi ở làn phía bên trái.",
            "Đi ở làn giữa.",
            "Đi ở bất cứ làn nào nhưng phải bấm đèn cảnh báo nguy hiểm.",
        ),
        0,
        "Phương tiện tham gia giao thông di chuyển với tốc độ thấp hơn phải đi về bên phải (làn bên phải trong cùng).",
    ),
    _q(
        31, "rule", True, _ALL_CLASSES,
        "Hành vi vượt xe tại các vị trí có tầm nhìn hạn chế, đường vòng, đầu dốc có bị nghiêm cấm hay không?",
        (
            "Không bị nghiêm cấm.",
            "Không bị nghiêm cấm khi vội.",
            "Bị nghiêm cấm.",
            "Không bị nghiêm cấm khi đường vắng.",
        ),
        2,
        "Vượt xe tại nơi tầm nhìn bị che khuất, đường vòng, đầu dốc bị nghiêm cấm vì dễ gây tai nạn đối đầu.",
    ),
    _q(
        32, "rule", True, _ALL_CLASSES,
        "Tại nơi đường bộ giao nhau cùng mức với đường sắt chỉ có đèn tín hiệu hoặc chuông báo hiệu, khi đèn tín hiệu màu đỏ đã bật sáng hoặc có tiếng chuông báo hiệu, người tham gia giao thông phải dừng lại ngay và giữ khoảng cách tối thiểu bao nhiêu mét tính từ ray gần nhất?",
        (
            "5 mét.",
            "3 mét.",
            "4 mét.",
            "7 mét.",
        ),
        0,
        "Phải dừng lại ngay và giữ khoảng cách tối thiểu 5 mét tính từ đường ray gần nhất.",
    ),
    _q(
        33, "rule", True, _CAR_CLASSES,
        "Người lái xe phải làm gì khi điều khiển xe vào đường cao tốc?",
        (
            "Phải có tín hiệu xin vào và phải nhường đường cho xe đang chạy trên đường, khi thấy an toàn mới cho xe nhập vào dòng xe ở làn đường sát mép ngoài; nếu có làn đường tăng tốc thì phải cho xe chạy trên làn đường đó trước khi vào làn đường của đường cao tốc.",
            "Phải có tín hiệu xin vào và nhanh chóng vượt qua xe đang chạy trên đường để nhập vào dòng xe ở làn đường sát mép ngoài.",
            "Phải bật đèn cảnh báo nguy hiểm và chạy thẳng ra làn giữa ngay lập tức.",
        ),
        0,
        "Vào cao tốc phải bật tín hiệu, chạy trên làn tăng tốc (nếu có) và nhường đường cho xe đang chạy trên cao tốc.",
    ),
    _q(
        34, "rule", True, _CAR_CLASSES,
        "Người lái xe phải làm gì khi điều khiển xe ra khỏi đường cao tốc?",
        (
            "Chuyển dần sang làn đường phía bên phải, nếu có làn đường giảm tốc thì phải cho xe chạy trên làn đường đó trước khi rời khỏi đường cao tốc.",
            "Chuyển ngay sang làn đường phía bên phải, nếu lỡ đi quá lối ra có thể lùi xe lại sát lề đường.",
            "Dừng xe ở làn khẩn cấp rồi quay đầu đi ngược chiều về lối ra.",
        ),
        0,
        "Ra khỏi cao tốc phải chuyển dần sang phải, đi vào làn giảm tốc; tuyệt đối không lùi hay quay đầu nếu đi quá lối ra.",
    ),
    _q(
        35, "rule", True, _CAR_CLASSES,
        "Trên đường cao tốc, người lái xe được phép dừng xe, đỗ xe như thế nào?",
        (
            "Ở nơi có tầm nhìn thông thoáng hoặc sát dải phân cách giữa.",
            "Chỉ được dừng xe, đỗ xe ở nơi quy định; trường hợp buộc phải dừng, đỗ không đúng nơi quy định thì phải đưa xe ra khỏi phần đường xe chạy, nếu không thể được thì phải báo hiệu để người lái xe khác biết.",
            "Được dừng ở bất kỳ đoạn đường nào miễn là bật đèn xi-nhan phải.",
        ),
        1,
        "Trên cao tốc chỉ được dừng đỗ ở nơi quy định (trạm dừng nghỉ, làn dừng khẩn cấp khi xe gặp sự cố có đặt cảnh báo).",
    ),
    _q(
        36, "rule", True, _CAR_CLASSES,
        "Những trường hợp nào ghi dưới đây không được đi vào đường cao tốc trừ người, phương tiện, thiết bị phục vụ cho việc quản lý, bảo trì đường cao tốc?",
        (
            "Người đi bộ, xe thô sơ, xe gắn máy, xe mô tô và máy kéo; xe máy chuyên dùng có tốc độ thiết kế nhỏ hơn 70 km/h.",
            "Xe mô tô phân khối lớn và xe ô tô con.",
            "Người đi bộ và xe tải trên 10 tấn.",
        ),
        0,
        "Người đi bộ, xe thô sơ, xe gắn máy, mô tô và máy kéo/xe máy chuyên dùng có tốc độ thiết kế dưới 70 km/h không được vào đường cao tốc.",
    ),
    _q(
        37, "rule", True, _CAR_CLASSES,
        "Người điều khiển phương tiện tham gia giao thông trong hầm đường bộ ngoài việc phải tuân thủ các quy tắc giao thông còn phải thực hiện những quy định nào dưới đây?",
        (
            "Xe cơ giới, xe máy chuyên dùng phải bật đèn; xe thô sơ phải bật đèn hoặc có vật phát sáng báo hiệu; chỉ được dừng xe, đỗ xe ở nơi quy định.",
            "Xe cơ giới phải bật đèn chiếu xa (đèn pha); được phép quay đầu xe nếu trong hầm không có xe ngược chiều.",
            "Chỉ bật đèn khi trong hầm bị mất điện và được phép lùi xe.",
        ),
        0,
        "Trong hầm đường bộ bắt buộc bật đèn (đèn chiếu gần), không được vượt, lùi, quay đầu xe và chỉ dừng đỗ nơi quy định.",
    ),
    _q(
        38, "rule", True, _ALL_CLASSES,
        "Khi người điều khiển giao thông (CSGT) giơ tay thẳng đứng để báo hiệu cho người tham gia giao thông biết thì phải đi như thế nào?",
        (
            "Người tham gia giao thông ở phía trước và ở phía sau người điều khiển giao thông phải dừng lại.",
            "Người tham gia giao thông ở tất cả các hướng đều phải dừng lại.",
            "Người tham gia giao thông ở bên phải và bên trái được đi.",
        ),
        1,
        "Tay giơ thẳng đứng: người tham gia giao thông ở TẤT CẢ các hướng đều phải dừng lại.",
    ),
    _q(
        39, "rule", True, _ALL_CLASSES,
        "Khi người điều khiển giao thông (CSGT) giang ngang hai tay hoặc một tay để báo hiệu cho người tham gia giao thông thì đi như thế nào?",
        (
            "Người tham gia giao thông ở phía trước và ở phía sau người điều khiển giao thông phải dừng lại; người ở phía bên phải và bên trái được đi tất cả các hướng.",
            "Người tham gia giao thông ở phía trước và phía sau được đi; bên phải và bên trái dừng lại.",
            "Tất cả các hướng đều phải dừng lại.",
        ),
        0,
        "Giang ngang tay: phía trước và sau lưng CSGT phải DỪNG LẠI; phía bên phải và bên trái được đi.",
    ),
    _q(
        40, "rule", True, _ALL_CLASSES,
        "Trên đường giao thông, khi hiệu lệnh của người điều khiển giao thông trái với hiệu lệnh của đèn hoặc biển báo hiệu thì người tham gia giao thông phải chấp hành theo hiệu lệnh nào?",
        (
            "Hiệu lệnh của người điều khiển giao thông.",
            "Hiệu lệnh của đèn điều khiển giao thông.",
            "Hiệu lệnh của biển báo hiệu đường bộ.",
            "Theo quyết định của người tham gia giao thông nhưng phải đảm bảo an toàn.",
        ),
        0,
        "Thứ tự hiệu lực cao nhất là hiệu lệnh của người điều khiển giao thông (CSGT), sau đó mới đến đèn tín hiệu, biển báo, vạch kẻ đường.",
    ),
    _q(
        41, "rule", True, _ALL_CLASSES,
        "Khi điều khiển xe chạy trên đường, người lái xe phải mang theo các loại giấy tờ gì?",
        (
            "Giấy chứng nhận tốt nghiệp khóa đào tạo của hạng xe đang điều khiển, đăng ký xe, giấy chứng nhận bảo hiểm TNDS.",
            "Giấy phép lái xe phù hợp với loại xe đó, đăng ký xe, giấy chứng nhận kiểm định kỹ thuật và bảo vệ môi trường (nếu quy định), giấy chứng nhận bảo hiểm trách nhiệm dân sự của chủ xe cơ giới và các giấy tờ khác theo quy định.",
            "Lệnh vận chuyển, đăng ký xe, giấy phép lưu hành đặc biệt.",
        ),
        1,
        "Phải mang đủ GPLX phù hợp, đăng ký xe, đăng kiểm (đối với ô tô/xe thuộc diện kiểm định) và bảo hiểm TNDS bắt buộc (bản giấy hoặc tích hợp VNeID hợp lệ).",
    ),
    _q(
        42, "rule", True, _ALL_CLASSES,
        "Tại nơi đường giao nhau không có báo hiệu đi theo vòng xuyến, người điều khiển phương tiện phải nhường đường như thế nào là đúng quy tắc giao thông?",
        (
            "Phải nhường đường cho xe đi đến từ bên phải.",
            "Xe báo hiệu xin đường trước xe đó được đi trước.",
            "Phải nhường đường cho xe đi đến từ bên trái.",
        ),
        0,
        "Không có vòng xuyến thì nhường đường cho xe đi đến từ bên PHẢI; có vòng xuyến thì nhường đường cho xe đi từ bên TRÁI.",
    ),
    _q(
        43, "rule", True, _ALL_CLASSES,
        "Tại nơi đường giao nhau có vạch kẻ đường dành cho người đi bộ, khi có người đi bộ đang đi trên phần đường dành cho người đi bộ, người lái xe phải làm gì?",
        (
            "Bấm còi liên tục để người đi bộ đi nhanh hơn.",
            "Giảm tốc độ và nhường đường cho người đi bộ, xe lăn của người khuyết tật qua đường.",
            "Tăng tốc vượt qua trước khi người đi bộ bước tới làn xe mình.",
        ),
        1,
        "Luôn phải quan sát, giảm tốc độ và nhường đường cho người đi bộ và xe lăn qua đường an toàn.",
    ),
    _q(
        44, "rule", True, _ALL_CLASSES,
        "Người điều khiển phương tiện giao thông đường bộ phải giảm tốc độ đến mức không nguy hiểm (có thể dừng lại một cách an toàn) trong trường hợp nào dưới đây?",
        (
            "Khi có báo hiệu cảnh báo nguy hiểm hoặc có chướng ngại vật trên đường; khi chuyển hướng xe chạy hoặc tầm nhìn bị hạn chế; khi qua nơi đường bộ giao nhau; đường vòng, đường có địa hình quanh co, đèo dốc.",
            "Khi chạy trên đường cao tốc có dải phân cách cứng và tầm nhìn thông thoáng.",
            "Chỉ khi đi vào ban đêm có sương mù.",
        ),
        0,
        "Phải giảm tốc độ đến mức có thể dừng an toàn khi có biển cảnh báo nguy hiểm, chướng ngại vật, giao lộ, đường vòng, đèo dốc, trường học, bệnh viện.",
    ),
    _q(
        45, "rule", True, _ALL_CLASSES,
        "Khi có tín hiệu của xe được quyền ưu tiên, người tham gia giao thông phải làm gì?",
        (
            "Phải nhanh chóng giảm tốc độ, tránh hoặc dừng lại sát lề đường bên phải để nhường đường; không được gây cản trở xe được quyền ưu tiên.",
            "Giữ nguyên tốc độ và làn đường nếu xe mình đang đi đúng làn.",
            "Tăng tốc chạy phía trước xe ưu tiên để không làm chậm xe ưu tiên.",
        ),
        0,
        "Khi có tín hiệu xe ưu tiên (còi, đèn) phải nhanh chóng giảm tốc độ, tránh hoặc dừng sát lề phải để nhường đường.",
    ),
    _q(
        46, "rule", True, _CAR_CLASSES,
        "Trên đường cao tốc, người lái xe xử lý như thế nào khi đã vượt quá lối ra của đường định rẽ?",
        (
            "Quay xe, chạy trên lề đường bên phải và rẽ tại lối ra.",
            "Lùi xe sát lề đường bên phải và rẽ tại lối ra.",
            "Tiếp tục chạy đến lối ra tiếp theo.",
        ),
        2,
        "Tuyệt đối cấm lùi hoặc quay đầu xe trên cao tốc; nếu lỡ quá lối ra phải tiếp tục chạy tới lối ra tiếp theo.",
    ),
    _q(
        47, "rule", True, _CAR_CLASSES,
        "Trên đường cao tốc, người lái xe có được phép lùi xe hay không?",
        (
            "Được phép lùi trên làn dừng khẩn cấp.",
            "Không được phép lùi xe.",
            "Được phép lùi vào ban đêm khi không có xe phía sau.",
        ),
        1,
        "Nghiêm cấm lùi xe, đi ngược chiều hoặc quay đầu xe trên đường cao tốc (cả ở làn dừng xe khẩn cấp).",
    ),
    _q(
        48, "rule", True, _ALL_CLASSES,
        "Khi đang điều khiển xe trên đường gặp xe cơ giới đang lùi, người lái xe xử lý thế nào để bảo đảm an toàn?",
        (
            "Bấm còi thật to để xe kia dừng lùi.",
            "Tăng tốc vượt nhanh qua phía sau xe đang lùi.",
            "Chủ động giảm tốc độ, nhường đường hoặc dừng lại ở khoảng cách an toàn cho đến khi xe đó hoàn thành việc lùi.",
        ),
        2,
        "Cần giảm tốc độ, giữ khoảng cách an toàn và nhường đường để tránh va chạm vào điểm mù phía sau xe đang lùi.",
    ),
    _q(
        49, "ethics", True, _ALL_CLASSES,
        "Người lái xe và người có mặt tại hiện trường vụ tai nạn giao thông không thực hiện hành vi nào dưới đây?",
        (
            "Đặt các biển cảnh báo hoặc vật báo hiệu ở phía trước và phía sau hiện trường xảy ra tai nạn để cảnh báo.",
            "Kiểm tra khả năng xảy ra hỏa hoạn do nhiên liệu bị rò rỉ; bảo vệ hiện trường vụ tai nạn và cấp cứu người bị thương.",
            "Xâm phạm tính mạng, sức khỏe, tài sản của người bị nạn và người gây tai nạn; lợi dụng việc xảy ra tai nạn để hành hung, đe dọa, kích động.",
        ),
        2,
        "Nghiêm cấm xâm phạm tính mạng, sức khỏe, tài sản của người bị nạn/gây tai nạn hoặc lợi dụng tai nạn để kích động, hành hung.",
    ),
    _q(
        50, "ethics", True, _ALL_CLASSES,
        "Khi xảy ra tai nạn giao thông, có người bị thương nghiêm trọng, người lái xe và người có mặt tại hiện trường vụ tai nạn phải thực hiện các công việc gì?",
        (
            "Thực hiện sơ cứu ban đầu trong trường hợp khẩn cấp; thông báo vụ tai nạn đến cơ quan công an hoặc Ủy ban nhân dân nơi gần nhất.",
            "Nhanh chóng lái xe gây tai nạn hoặc đi nhờ xe khác ra khỏi hiện trường vụ tai nạn.",
            "Đợi người nhà nạn nhân đến mới được đưa đi cấp cứu.",
        ),
        0,
        "Phải giữ nguyên hiện trường, cấp cứu người bị nạn và báo ngay cho cơ quan công an, y tế hoặc chính quyền gần nhất.",
    ),
    _q(
        51, "ethics", True, _ALL_CLASSES,
        "Trong đoạn đường hai chiều tại khu đông dân cư đang ùn tắc, người điều khiển xe mô tô hai bánh có văn hóa giao thông sẽ lựa chọn cách xử lý nào dưới đây?",
        (
            "Cho xe lấn sang làn ngược chiều để nhanh chóng thoát khỏi nơi ùn tắc.",
            "Điều khiển xe lên vỉa hè để đi nhanh hơn.",
            "Kiên nhẫn tuân thủ hướng dẫn của người điều khiển giao thông hoặc tín hiệu giao thông, di chuyển trên đúng phần đường bên phải theo chiều đi, nhường đường cho các phương tiện đi ngược chiều để nút tắc nhanh chóng được giải tỏa.",
        ),
        2,
        "Tuyệt đối không leo vỉa hè hay lấn làn ngược chiều khi ùn tắc; kiên nhẫn xếp hàng đúng làn bên phải.",
    ),
    _q(
        52, "transport", True, _CAR_CLASSES,
        "Hành vi bỏ trốn sau khi gây tai nạn để trốn tránh trách nhiệm hoặc khi có điều kiện mà cố ý không cứu giúp người bị tai nạn giao thông có bị nghiêm cấm hay không?",
        (
            "Không bị nghiêm cấm.",
            "Nghiêm cấm tùy từng trường hợp cụ thể.",
            "Bị nghiêm cấm.",
        ),
        2,
        "Bỏ trốn sau khi gây tai nạn hoặc có điều kiện mà cố ý không cứu giúp người bị nạn là hành vi bị nghiêm cấm (có thể bị truy cứu trách nhiệm hình sự).",
    ),
    _q(
        53, "technique", True, _CAR_CLASSES,
        "Khi điều khiển xe ô tô qua đoạn đường ngập nước, người lái xe cần thực hiện các thao tác nào dưới đây để đảm bảo an toàn?",
        (
            "Tăng thật nhiều ga và giữ số cao phóng nhanh qua chỗ ngập.",
            "Ước lượng độ sâu ngập nước; nếu qua được thì về số thấp (số 1 hoặc số 2), giữ đều ga, không đạp côn hoặc tắt máy giữa chừng; ra khỏi chỗ ngập rà nhẹ phanh để làm khô má phanh.",
            "Tắt máy để tránh thủy kích rồi nhờ người đẩy qua.",
        ),
        1,
        "Đi qua vùng ngập (nếu đủ an toàn) phải đi số thấp, giữ đều ga để nước không trào vào ống xả/họng hút, và rà phanh sau khi qua.",
    ),
    _q(
        54, "technique", True, _CAR_CLASSES,
        "Khi điều khiển ô tô xuống đường dốc dài, độ dốc cao, người lái xe số sàn cần thực hiện các thao tác nào dưới đây để đảm bảo an toàn?",
        (
            "Nhả hết bàn đạp ga, về số thấp (phù hợp với độ dốc) kết hợp phanh chân với mức độ phù hợp để kiểm soát tốc độ.",
            "Cắt côn (đạp hết bàn đạp ly hợp) hoặc về số 0 (số mo) cho xe trôi tự do để tiết kiệm xăng.",
            "Kéo phanh tay liên tục suốt quãng đường xuống dốc.",
        ),
        0,
        "Xuống dốc dài phải về số thấp để phanh bằng động cơ kết hợp nhấp phanh chân; cấm về số 0 hoặc đạp côn thả trôi vì dễ mất phanh do cháy má phanh.",
    ),
    _q(
        55, "technique", True, _CAR_CLASSES,
        "Khi điều khiển xe ô tô có hộp số tự động đi xuống dốc cao, dài, người lái xe cần làm gì?",
        (
            "Chuyển cần số sang vị trí N (mo) để xe trôi nhanh hơn.",
            "Chuyển cần số sang chế độ số thấp (L, S, M-, hoặc 1, 2) để tận dụng lực hãm của động cơ, kết hợp rà phanh khi cần thiết.",
            "Giữ nguyên số D và đạp phanh liên tục không nhả.",
        ),
        1,
        "Với xe số tự động khi xuống dốc dài cần chuyển sang số thấp (L/S/M-/1/2) để hãm động cơ, tránh quá nhiệt mất phanh.",
    ),
    _q(
        56, "technique", True, _MOTO_CLASSES,
        "Khi điều khiển xe gắn máy, mô tô xuống dốc dài, người lái xe cần thực hiện như thế nào để bảo đảm an toàn?",
        (
            "Giữ tay ga ở mức phù hợp, sử dụng đồng thời cả phanh trước và phanh sau để giảm tốc độ; đối với xe số thì về số thấp để hãm bằng động cơ.",
            "Nhả hết ga, tắt khóa điện cho xe tự trôi xuống dốc.",
            "Chỉ bóp thật chặt phanh trước để dừng gấp.",
        ),
        0,
        "Cấm tắt máy thả trôi dốc; đối với xe số phải về số thấp và phối hợp đều phanh trước - sau.",
    ),
    _q(
        57, "technique", True, _CAR_CLASSES,
        "Khi xe ô tô bị hỏng bất ngờ tại vị trí giao nhau giữa đường bộ và đường sắt, người lái xe phải làm gì?",
        (
            "Nhanh chóng đặt biển cảnh báo trên đường sắt cách tối thiểu 500 mét về hai phía để báo hiệu cho người lái tàu và tìm cách báo cho người quản lý đường sắt, nhà ga nơi gần nhất, đồng thời bằng mọi biện pháp nhanh chóng đưa ô tô ra khỏi phạm vi an toàn đường sắt.",
            "Cố gắng ngồi trong xe đề máy liên tục cho đến khi tàu hỏa đến gần mới chạy ra.",
            "Khóa cửa xe lại và đi tìm thợ sửa chữa.",
        ),
        0,
        "Ưu tiên tính mạng, đặt báo hiệu cách tối thiểu 500m về hai phía đường sắt, báo ga/gác chắn và tìm mọi cách đẩy xe khỏi đường ray.",
    ),
    _q(
        58, "structure", True, _CAR_CLASSES,
        "Khi lái xe ô tô qua đường sắt không có rào chắn, không có người điều khiển giao thông, người lái xe thực hiện thao tác nào dưới đây để đảm bảo an toàn?",
        (
            "Tạm dừng xe tại vị trí cách đường sắt tối thiểu 5 mét, hạ kính cửa, tắt các thiết bị âm thanh trên xe, quan sát cả hai phía; nếu không có tàu chạy tới thì về số thấp, tăng ga nhẹ để vượt qua (không chuyển số khi đang trên đường ray).",
            "Tăng tốc thật nhanh để vượt qua ngay mà không cần dừng quan sát.",
            "Dừng ngay trên đường ray để quan sát rồi mới đi tiếp.",
        ),
        0,
        "Dừng trước đường sắt tối thiểu 5m, hạ kính, tắt nhạc, quan sát hai hướng rồi đi số thấp vượt dứt khoát (không sang số giữa đường ray).",
    ),
    _q(
        59, "structure", True, _CAR_CLASSES,
        "Khi mở cửa xe ô tô để xuống xe bên phía đường xe chạy, người lái xe và hành khách phải thực hiện như thế nào?",
        (
            "Mở mạnh cửa ngay lập tức để người đi đường tránh.",
            "Quan sát tình hình giao thông phía trước và phía sau (qua gương hoặc ngoái đầu); chỉ hé mở cửa khi bảo đảm an toàn, không gây nguy hiểm cho người và xe khác.",
            "Nhờ người đi đường giữ cửa giúp.",
        ),
        1,
        "Bắt buộc quan sát kỹ phía trước và sau (khuyến khích mở cửa kiểu Hà Lan - dùng tay xa cửa để xoay người quan sát phía sau) rồi mới mở cửa từ từ.",
    ),
    _q(
        60, "rule", True, _ALL_CLASSES,
        "Khi điều khiển xe trên đường vòng, khuất tầm nhìn, người lái xe cần phải làm gì để bảo đảm an toàn?",
        (
            "Đi đúng làn đường, đúng tốc độ quy định, không được vượt xe khác.",
            "Đi sang làn đường của xe ngược chiều để mở rộng tầm nhìn và vượt xe khác.",
            "Cho xe đi sát bên trái đường và bấm còi liên tục.",
        ),
        0,
        "Trên đường vòng, khuất tầm nhìn phải giảm tốc độ, đi đúng làn bên phải và tuyệt đối không được vượt xe.",
    ),

    # =========================================================================
    # PHẦN 2: CÂU HỎI CÁC CHUYÊN ĐỀ KHÁC (critical=False, IDs 61..145)
    # =========================================================================

    # --- RULE (Khái niệm & Quy tắc giao thông) ---
    _q(
        61, "rule", False, _ALL_CLASSES,
        "Phần của đường bộ được sử dụng cho các phương tiện giao thông qua lại là gì?",
        ("Phần mặt đường và lề đường.", "Phần đường xe chạy.", "Phần đường xe cơ giới."),
        1,
        "'Phần đường xe chạy' là phần của đường bộ được sử dụng cho các phương tiện giao thông qua lại.",
    ),
    _q(
        62, "rule", False, _ALL_CLASSES,
        "'Làn đường' là gì?",
        (
            "Là một phần của phần đường xe chạy được chia theo chiều dọc của đường, sử dụng cho xe chạy.",
            "Là một phần của phần đường xe chạy được chia theo chiều dọc của đường, có bề rộng đủ cho xe chạy an toàn.",
            "Là đường cho xe ô tô chạy, dừng, đỗ an toàn.",
        ),
        1,
        "Làn đường là một phần của phần đường xe chạy chia theo chiều dọc và có bề rộng đủ cho xe chạy an toàn.",
    ),
    _q(
        63, "rule", False, _ALL_CLASSES,
        "Khái niệm 'Phương tiện giao thông cơ giới đường bộ' gồm những loại xe nào?",
        (
            "Gồm xe ô tô; máy kéo; xe mô tô hai bánh; xe mô tô ba bánh; xe gắn máy; xe cơ giới dùng cho người khuyết tật và xe máy chuyên dùng.",
            "Gồm xe ô tô; máy kéo; rơ-moóc hoặc sơ-mi rơ-moóc được kéo bởi xe ô tô, máy kéo; xe mô tô hai bánh; xe mô tô ba bánh; xe gắn máy (kể cả xe máy điện) và các loại xe tương tự.",
        ),
        1,
        "Phương tiện giao thông cơ giới đường bộ gồm ô tô, máy kéo, rơ-moóc/sơ-mi rơ-moóc được kéo, mô tô 2-3 bánh, xe gắn máy (kể cả xe máy điện) — không gồm xe máy chuyên dùng.",
    ),
    _q(
        64, "rule", False, _ALL_CLASSES,
        "'Người lái xe' được hiểu như thế nào trong quy tắc giao thông đường bộ?",
        (
            "Là người điều khiển xe cơ giới.",
            "Là người điều khiển xe thô sơ.",
            "Là người điều khiển xe có gắn động cơ.",
        ),
        0,
        "Theo Luật GTĐB, 'Người lái xe' là người điều khiển xe cơ giới.",
    ),
    _q(
        65, "rule", False, _ALL_CLASSES,
        "'Dừng xe' được hiểu như thế nào là đúng quy tắc giao thông?",
        (
            "Là trạng thái đứng yên tạm thời của phương tiện giao thông trong một khoảng thời gian cần thiết đủ để cho người lên, xuống phương tiện, xếp dỡ hàng hóa hoặc thực hiện công việc khác.",
            "Là trạng thái đứng yên của phương tiện giao thông không giới hạn thời gian.",
        ),
        0,
        "Dừng xe là đứng yên tạm thời trong khoảng thời gian cần thiết; Đỗ xe là đứng yên không giới hạn thời gian.",
    ),
    _q(
        66, "rule", False, _ALL_CLASSES,
        "Người lái xe ô tô, mô tô phải bật đèn tín hiệu báo rẽ (xi-nhan) khi nào?",
        (
            "Sau khi đã cho xe chuyển hướng.",
            "Trước khi cho xe chuyển hướng ở khoảng cách an toàn, bảo đảm người tham gia giao thông khác quan sát được.",
            "Chỉ bật khi có CSGT đứng tại ngã tư.",
        ),
        1,
        "Phải giảm tốc độ và có tín hiệu báo hướng rẽ trước khi chuyển hướng để các phương tiện khác chủ động phòng tránh.",
    ),
    _q(
        67, "rule", False, _ALL_CLASSES,
        "Khi tránh xe đi ngược chiều, các xe phải nhường đường như thế nào là đúng quy tắc giao thông?",
        (
            "Nơi đường hẹp chỉ đủ cho một xe chạy và có chỗ tránh xe thì xe nào ở gần chỗ tránh hơn phải vào vị trí tránh, nhường đường cho xe kia đi.",
            "Xe xuống dốc phải nhường đường cho xe đang lên dốc.",
            "Xe nào có chỗ tránh thì phải nhường; xe xuống dốc nhường xe lên dốc; xe phía có chướng ngại vật nhường xe không có chướng ngại vật — cả hai ý đều đúng.",
        ),
        2,
        "Khi tránh xe ngược chiều: xe gần chỗ tránh vào tránh, xe xuống dốc nhường xe lên dốc, xe phía đường có chướng ngại vật nhường xe phía không có.",
    ),
    _q(
        68, "rule", False, _ALL_CLASSES,
        "Trên đường có hai chiều xe chạy, khi muốn vượt xe cơ giới phía trước, người lái xe phải vượt về phía nào?",
        (
            "Vượt về bên phải của xe phía trước.",
            "Vượt về bên trái của xe phía trước (trừ các trường hợp đặc biệt như xe trước có tín hiệu rẽ trái hoặc đang rẽ trái, xe điện chạy giữa đường, xe chuyên dùng làm việc trên đường).",
        ),
        1,
        "Xe xin vượt phải vượt về bên trái, trừ khi xe phía trước đang có tín hiệu rẽ trái / đang rẽ trái hoặc xe chuyên dùng làm việc giữa đường.",
    ),
    _q(
        69, "rule", False, _ALL_CLASSES,
        "Khi có tín hiệu đèn giao thông màu vàng nhấp nháy, người điều khiển phương tiện phải đi như thế nào?",
        (
            "Phải dừng lại trước vạch dừng.",
            "Được đi nhưng phải giảm tốc độ, chú ý quan sát, nhường đường cho người đi bộ qua đường hoặc các phương tiện khác.",
            "Tăng tốc nhanh để qua nút giao.",
        ),
        1,
        "Đèn vàng nhấp nháy báo hiệu được đi nhưng phải giảm tốc độ, chú ý quan sát và nhường đường cho người đi bộ.",
    ),
    _q(
        70, "rule", False, _ALL_CLASSES,
        "Khi đèn tín hiệu giao thông chuyển sang màu vàng (không nhấp nháy), người lái xe phải xử lý thế nào?",
        (
            "Phải dừng lại trước vạch dừng; nếu đã đi quá vạch dừng hoặc đã quá gần vạch dừng đến mức dừng lại có thể gây nguy hiểm thì được đi tiếp.",
            "Luôn tăng ga vượt qua ngã tư trước khi bật đèn đỏ.",
        ),
        0,
        "Đèn vàng là phải dừng lại trước vạch dừng, trừ trường hợp đã vượt quá vạch dừng hoặc quá gần không thể dừng an toàn.",
    ),
    _q(
        71, "rule", False, _ALL_CLASSES,
        "Vạch kẻ đường nào dưới đây là vạch phân chia hai chiều xe chạy (vạch tim đường), xe không được lấn làn, không được đè lên vạch?",
        (
            "Vạch màu trắng nét đứt.",
            "Vạch màu vàng nét liền.",
            "Vạch màu trắng nét liền phân làn cùng chiều.",
        ),
        1,
        "Theo QCVN 41: Vạch màu VÀNG phân chia 2 chiều xe chạy ngược chiều; vạch màu TRẮNG phân chia các làn cùng chiều. Nét liền không được đè/lấn.",
    ),
    _q(
        72, "rule", False, _ALL_CLASSES,
        "Khi đỗ xe ô tô sát lề đường bên phải theo chiều đi của mình, bánh xe gần nhất không được cách xa lề đường, hè phố quá bao nhiêu mét?",
        ("0,25 mét.", "0,50 mét.", "0,75 mét.", "1,00 mét."),
        0,
        "Bánh xe gần nhất khi dừng đỗ sát lề đường không được cách xa lề đường, hè phố quá 0,25 mét.",
    ),
    _q(
        73, "rule", False, _ALL_CLASSES,
        "Người lái xe không được lùi xe, dừng xe, đỗ xe cách miệng cổng trụ sở cơ quan, tổ chức và cách nơi giao nhau tối thiểu bao nhiêu mét?",
        ("Cách cổng cơ quan trong phạm vi 5 mét và cách mép đường giao nhau tối thiểu 5 mét.", "Cách 10 mét.", "Cách 2 mét."),
        0,
        "Không được dừng, đỗ xe trước cổng và trong phạm vi 5 mét hai bên cổng trụ sở cơ quan, tổ chức; không dừng đỗ trong phạm vi 5 mét tính từ mép đường giao nhau.",
    ),
    _q(
        74, "rule", False, _MOTO_CLASSES,
        "Người điều khiển xe mô tô hai bánh, xe gắn máy chỉ được chở một người, trừ trường hợp nào thì được chở tối đa hai người?",
        (
            "Chở người bệnh đi cấp cứu; áp giải người có hành vi vi phạm pháp luật; trẻ em dưới 14 tuổi (hoặc dưới 12 tuổi theo quy định mới).",
            "Chở người thân trong gia đình đi dạo phố.",
            "Chở thêm trẻ em khi có mũ bảo hiểm cho cả 3 người.",
        ),
        0,
        "Chỉ được chở tối đa 2 người trên xe mô tô 2 bánh trong 3 trường hợp: chở người bệnh đi cấp cứu, áp giải người vi phạm pháp luật, hoặc chở trẻ em dưới 12/14 tuổi.",
    ),
    _q(
        75, "rule", False, _ALL_CLASSES,
        "Người điều khiển xe mô tô, xe gắn máy, xe đạp máy (kể cả xe máy điện) bắt buộc phải đội mũ bảo hiểm như thế nào?",
        (
            "Đội mũ bảo hiểm đạt chuẩn nhưng không cần cài quai khi đi chậm.",
            "Đội mũ bảo hiểm có cài quai đúng quy cách cho cả người điều khiển và người ngồi trên xe.",
        ),
        1,
        "Cả người lái và người ngồi sau bắt buộc phải đội mũ bảo hiểm có cài quai đúng quy cách.",
    ),

    # --- SPEED (Tốc độ & Khoảng cách an toàn) ---
    _q(
        76, "speed", False, _ALL_CLASSES,
        "Trên đường bộ (trừ đường cao tốc) trong khu vực đông dân cư, đường đôi có dải phân cách giữa hoặc đường một chiều có từ hai làn xe cơ giới trở lên, tốc độ tối đa cho phép đối với ô tô con, ô tô tải đến 3,5 tấn, mô tô là bao nhiêu?",
        ("50 km/h.", "60 km/h.", "70 km/h.", "80 km/h."),
        1,
        "Trong khu dân cư: đường đôi có dải phân cách giữa hoặc 1 chiều >= 2 làn có tốc độ tối đa là 60 km/h.",
    ),
    _q(
        77, "speed", False, _ALL_CLASSES,
        "Trên đường bộ trong khu vực đông dân cư, đường hai chiều không có dải phân cách giữa hoặc đường một chiều có một làn xe cơ giới, tốc độ tối đa cho phép là bao nhiêu?",
        ("40 km/h.", "50 km/h.", "60 km/h."),
        1,
        "Trong khu dân cư: đường 2 chiều không dải phân cách hoặc đường 1 chiều 1 làn có tốc độ tối đa là 50 km/h.",
    ),
    _q(
        78, "speed", False, _ALL_CLASSES,
        "Trên đường bộ ngoài khu vực đông dân cư, đường đôi có dải phân cách giữa (trừ đường cao tốc), loại xe nào tham gia giao thông với tốc độ tối đa cho phép là 90 km/h?",
        (
            "Xe ô tô con, xe ô tô chở người đến 30 chỗ (trừ xe buýt), ô tô tải có trọng tải nhỏ hơn hoặc bằng 3,5 tấn.",
            "Xe ô tô buýt, xe đầu kéo kéo sơ-mi rơ-moóc, xe mô tô.",
            "Xe gắn máy và xe máy chuyên dùng.",
        ),
        0,
        "Ngoài khu dân cư đường đôi có dải phân cách giữa: ô tô con, khách <=30 chỗ (trừ buýt), tải <=3,5 tấn được chạy tối đa 90 km/h.",
    ),
    _q(
        79, "speed", False, _ALL_CLASSES,
        "Trên đường bộ ngoài khu vực đông dân cư, đường hai chiều không có dải phân cách giữa, tốc độ tối đa cho phép đối với xe ô tô con, ô tô chở người đến 30 chỗ (trừ xe buýt), ô tô tải đến 3,5 tấn là bao nhiêu?",
        ("70 km/h.", "80 km/h.", "90 km/h."),
        1,
        "Ngoài khu dân cư đường 2 chiều không dải phân cách giữa: nhóm xe con/tải nhỏ tối đa 80 km/h.",
    ),
    _q(
        80, "speed", False, _ALL_CLASSES,
        "Trên đường bộ ngoài khu vực đông dân cư, đường đôi có dải phân cách giữa, tốc độ tối đa cho phép đối với xe mô tô (xe máy trên 50cc) là bao nhiêu?",
        ("60 km/h.", "70 km/h.", "80 km/h."),
        1,
        "Xe mô tô ngoài khu dân cư: tối đa 70 km/h (đường đôi có dải phân cách) và 60 km/h (đường 2 chiều không dải phân cách).",
    ),
    _q(
        81, "speed", False, _ALL_CLASSES,
        "Xe gắn máy (dung tích dưới 50 cm3 hoặc xe máy điện công suất không quá 4 kW) và xe máy chuyên dùng khi tham gia giao thông có tốc độ tối đa là bao nhiêu?",
        ("30 km/h.", "40 km/h.", "50 km/h."),
        1,
        "Xe gắn máy và xe máy chuyên dùng có tốc độ tối đa cho phép là 40 km/h (cả trong và ngoài khu dân cư).",
    ),
    _q(
        82, "speed", False, _CAR_CLASSES,
        "Khi tham gia giao thông trên đoạn đường có biển báo hiệu 'Cự ly tối thiểu giữa hai xe', người lái xe phải giữ khoảng cách an toàn như thế nào khi mặt đường khô ráo ở tốc độ từ trên 60 km/h đến 80 km/h?",
        ("35 mét.", "55 mét.", "70 mét.", "100 mét."),
        1,
        "Bảng khoảng cách an toàn (đường khô): <=60 km/h là 35m; 60-80 km/h là 55m; 80-100 km/h là 70m; 100-120 km/h là 100m.",
    ),
    _q(
        83, "speed", False, _CAR_CLASSES,
        "Khi điều khiển xe chạy với tốc độ từ trên 80 km/h đến 100 km/h trên đường cao tốc khô ráo, khoảng cách an toàn tối thiểu giữa hai xe là bao nhiêu?",
        ("55 mét.", "70 mét.", "100 mét."),
        1,
        "Tốc độ trên 80 đến 100 km/h: khoảng cách an toàn tối thiểu trên đường khô ráo là 70 mét.",
    ),
    _q(
        84, "speed", False, _CAR_CLASSES,
        "Khi điều khiển xe chạy với tốc độ từ trên 100 km/h đến 120 km/h trên đường cao tốc khô ráo, khoảng cách an toàn tối thiểu giữa hai xe là bao nhiêu?",
        ("70 mét.", "85 mét.", "100 mét."),
        2,
        "Tốc độ trên 100 đến 120 km/h: khoảng cách an toàn tối thiểu là 100 mét.",
    ),
    _q(
        85, "speed", False, _ALL_CLASSES,
        "Khi điều khiển xe chạy với tốc độ dưới 60 km/h, để đảm bảo khoảng cách an toàn giữa hai xe, người lái xe phải thực hiện như thế nào?",
        (
            "Chủ động giữ khoảng cách an toàn phù hợp với xe chạy liền trước xe của mình; khoảng cách này tùy thuộc vào mật độ phương tiện, tình hình giao thông thực tế.",
            "Luôn giữ cố định đúng 5 mét.",
        ),
        0,
        "Dưới 60 km/h cần chủ động giữ khoảng cách an toàn phù hợp với mật độ giao thông và tốc độ thực tế để kịp phanh khi xe trước dừng đột ngột.",
    ),

    # --- ALCOHOL (Nồng độ cồn & Trách nhiệm) ---
    _q(
        86, "alcohol", False, _ALL_CLASSES,
        "Người lái xe có được phép điều khiển phương tiện khi uống rượu bia trước đó nhiều giờ nhưng trong hơi thở vẫn còn nồng độ cồn hay không?",
        (
            "Được phép nếu đã ngủ một giấc.",
            "Không được phép vì vi phạm quy định tuyệt đối không có nồng độ cồn trong máu hoặc hơi thở khi lái xe.",
        ),
        1,
        "Cơ thể có thể vẫn còn cồn sau nhiều giờ uống rượu bia. Miễn là máy đo còn phát hiện nồng độ cồn (> 0) thì vẫn bị nghiêm cấm lái xe.",
    ),
    _q(
        87, "alcohol", False, _ALL_CLASSES,
        "Khi CSGT yêu cầu kiểm tra nồng độ cồn mà người điều khiển phương tiện không chấp hành yêu cầu kiểm tra (thổi vào máy đo) thì bị xử lý như thế nào?",
        (
            "Không bị xử phạt vì chưa có kết quả đo.",
            "Bị xử phạt hành chính ở mức cao nhất tương đương mức kịch khung của vi phạm nồng độ cồn và tước GPLX / trừ hết điểm GPLX.",
        ),
        1,
        "Hành vi không chấp hành yêu cầu kiểm tra nồng độ cồn bị xử phạt tương đương mức cao nhất của vi phạm nồng độ cồn.",
    ),

    # --- TRANSPORT (Nghiệp vụ vận tải) ---
    _q(
        88, "transport", False, _CAR_CLASSES,
        "Thời gian làm việc của người lái xe ô tô kinh doanh vận tải không được lái xe liên tục quá bao nhiêu giờ và tổng thời gian trong một ngày không quá bao nhiêu giờ?",
        (
            "Không quá 4 giờ liên tục và không quá 10 giờ trong một ngày.",
            "Không quá 5 giờ liên tục và không quá 12 giờ trong một ngày.",
            "Không quá 6 giờ liên tục và không quá 8 giờ trong một ngày.",
        ),
        0,
        "Người lái xe kinh doanh vận tải không được lái liên tục quá 4 giờ và tổng thời gian lái xe trong 1 ngày không quá 10 giờ.",
    ),
    _q(
        89, "transport", False, _CAR_CLASSES,
        "Hàng siêu trường, siêu trọng được hiểu như thế nào là đúng?",
        (
            "Là hàng có kích thước hoặc trọng lượng vượt quá giới hạn quy định nhưng có thể tháo rời.",
            "Là hàng có kích thước hoặc trọng lượng vượt quá giới hạn quy định nhưng không thể tháo rời ra được.",
        ),
        1,
        "Hàng siêu trường, siêu trọng là hàng không thể tháo rời được khi xếp lên phương tiện vận chuyển.",
    ),
    _q(
        90, "transport", False, _HEAVY_CLASSES,
        "Người kinh doanh vận tải hàng hóa có nghĩa vụ gì khi xếp hàng hóa lên xe ô tô?",
        (
            "Chở vượt tải tối đa 20% nếu đường bằng phẳng.",
            "Xếp hàng đúng trọng tải, kích thước cho phép của xe và cầu đường; chằng buộc chắc chắn, không để rơi vãi trên đường.",
        ),
        1,
        "Phải xếp hàng hóa đúng tải trọng, kích thước cho phép và chằng buộc chắc chắn để không rơi vãi gây nguy hiểm.",
    ),
    _q(
        91, "transport", False, _CAR_CLASSES,
        "Hành khách đi trên xe ô tô chở khách có nghĩa vụ gì?",
        (
            "Chấp hành các quy định về bảo đảm trật tự, an toàn giao thông; thắt dây an toàn tại vị trí có trang bị dây an toàn; không mang hàng cấm, chất dễ cháy nổ lên xe.",
            "Được tự ý mở cửa xe khi xe chưa dừng hẳn.",
        ),
        0,
        "Hành khách phải thắt dây an toàn tại ghế có dây an toàn, tuân thủ nội quy an toàn và không mang chất dễ cháy nổ.",
    ),

    # --- ETHICS (Văn hóa & Đạo đức lái xe) ---
    _q(
        92, "ethics", False, _ALL_CLASSES,
        "Khái niệm về 'văn hóa giao thông' được hiểu như thế nào là đúng?",
        (
            "Là sự hiểu biết và chấp hành nghiêm chỉnh pháp luật về giao thông; là ý thức trách nhiệm với cộng đồng khi tham gia giao thông.",
            "Là ứng xử có văn hóa, có tình yêu thương con người trong các tình huống không may xảy ra khi tham gia giao thông.",
            "Cả hai ý trên đều đúng.",
        ),
        2,
        "Văn hóa giao thông bao gồm cả việc hiểu biết, chấp hành nghiêm pháp luật lẫn tinh thần trách nhiệm, ứng xử văn minh, nhân ái.",
    ),
    _q(
        93, "ethics", False, _ALL_CLASSES,
        "Khi điều khiển xe chạy trên đường vào ban đêm, khi gặp xe đi ngược chiều đang bật đèn pha (chiếu xa) làm chói mắt, người lái xe nên xử lý thế nào?",
        (
            "Bật lại đèn pha thật mạnh chiếu thẳng vào xe đối diện.",
            "Giảm tốc độ, giữ vững tay lái, không nhìn trực diện vào nguồn sáng mà nhìn chếch sang mép đường bên phải của mình, có thể nháy đèn pha-cốt nhắc nhẹ xe đối diện.",
        ),
        1,
        "Giảm tốc độ, nhìn mép đường bên phải để giữ hướng xe, tuyệt đối không trả đũa bằng cách rọi pha gây nguy hiểm kép.",
    ),
    _q(
        94, "ethics", False, _ALL_CLASSES,
        "Trên xe ô tô, người lái xe và người ngồi hàng ghế có trang bị dây đai an toàn phải thực hiện quy định gì?",
        (
            "Chỉ người lái xe phải thắt dây đai an toàn.",
            "Cả người lái xe và người ngồi trên xe tại các vị trí có trang bị dây đai an toàn đều bắt buộc phải thắt dây đai an toàn.",
        ),
        1,
        "Tất cả các vị trí ngồi trên ô tô có trang bị dây đai an toàn đều bắt buộc phải thắt dây khi xe tham gia giao thông.",
    ),

    # --- TECHNIQUE (Kỹ thuật lái xe) ---
    _q(
        95, "technique", False, _CAR_CLASSES,
        "Khi điều khiển xe ô tô qua đường ngập nước hoặc sau khi rửa xe, má phanh bị ướt làm giảm hiệu quả phanh, người lái xe cần làm gì?",
        (
            "Chạy tốc độ cao để gió làm khô phanh.",
            "Đi chậm và rà nhẹ bàn đạp phanh vài lần để tạo ma sát làm nóng và làm khô má phanh, khôi phục hiệu lực phanh.",
        ),
        1,
        "Đi chậm và rà nhẹ phanh một đoạn ngắn giúp nước bay hơi nhanh và kiểm tra ngay độ ăn của phanh.",
    ),
    _q(
        96, "technique", False, _CAR_CLASSES,
        "Khi khởi hành xe ô tô sử dụng hộp số tự động cần thực hiện thao tác nào trước khi chuyển cần số từ P sang D hoặc R?",
        (
            "Đạp phanh chân giữ chặt, sau đó mới chuyển cần số từ P sang D hoặc R.",
            "Đạp ga nhẹ cho vòng tua máy lên cao rồi gạt cần số sang D.",
        ),
        0,
        "Bắt buộc phải đạp giữ bàn đạp phanh chân trước khi chuyển cần số từ P sang D hoặc R để tránh xe vọt bất ngờ.",
    ),
    _q(
        97, "technique", False, _CAR_CLASSES,
        "Khi điều khiển xe ô tô trên đường trơn trượt, đường có bùn lầy hoặc trời mưa lớn, người lái xe xử lý thế nào để giữ ổn định?",
        (
            "Giữ tốc độ vừa phải, không đánh lái ngoặt và không phanh gấp đột ngột; giữ đều ga và tăng khoảng cách với xe phía trước.",
            "Đánh lái gấp và đạp phanh hết lực liên tục.",
        ),
        0,
        "Đường trơn trượt tuyệt đối tránh đánh lái gắt và phanh gấp để không bị mất lái hoặc trượt văng đuôi xe.",
    ),
    _q(
        98, "technique", False, _CAR_CLASSES,
        "Khi quay đầu xe ô tô ở nơi có tầm nhìn hẹp hoặc khu dân cư, người lái xe nên thực hiện như thế nào?",
        (
            "Đưa đầu xe về phía nguy hiểm, đưa đuôi xe về phía an toàn và quan sát kỹ các phía.",
            "Đưa đầu xe về phía an toàn, đưa đuôi xe về phía nguy hiểm.",
            "Quay đầu thật nhanh để không cản trở xe khác.",
        ),
        0,
        "Nguyên tắc quay đầu xe an toàn: đưa đầu xe về phía nguy hiểm (nơi dễ quan sát hơn), đưa đuôi xe về phía an toàn.",
    ),
    _q(
        99, "technique", False, _MOTO_CLASSES,
        "Khi điều khiển xe mô tô tay ga xuống dốc dài, độ dốc cao, người lái xe cần thực hiện các thao tác nào dưới đây để đảm bảo an toàn?",
        (
            "Giữ tay ga ở mức độ phù hợp (không tắt khóa điện, không nhả hết ga về chế độ trôi tự do hoàn toàn nếu mất lực hãm ly hợp), sử dụng phanh trước và phanh sau đồng đều.",
            "Tắt khóa điện cho xe trôi tự do.",
        ),
        0,
        "Xe tay ga giữ ga nhỏ vừa phải để giữ kết nối nồi côn giúp hãm động cơ nhẹ và phối hợp đều phanh trước - sau.",
    ),
    _q(
        100, "technique", False, _CAR_CLASSES,
        "Tầm nhìn bị hạn chế khi gặp sương mù dày đặc vào ban ngày hoặc ban đêm, người lái xe ô tô phải sử dụng đèn nào?",
        (
            "Bật đèn chiếu xa (đèn pha) hết cỡ.",
            "Giảm tốc độ, bật đèn sương mù (đèn gầm) và đèn chiếu gần (đèn cốt) để ánh sáng không bị phản chiếu ngược vào mắt.",
        ),
        1,
        "Trong sương mù, bật đèn pha sẽ bị hạt sương phản xạ gây lóa mù tầm nhìn; phải dùng đèn sương mù và đèn cốt.",
    ),

    # --- STRUCTURE (Cấu tạo & Sửa chữa xe) ---
    _q(
        101, "structure", False, _CAR_CLASSES,
        "Kính chắn gió của xe ô tô phải đảm bảo yêu cầu nào dưới đây?",
        (
            "Là loại kính an toàn, kính nhiều lớp, đúng quy cách, không rạn nứt, đảm bảo hình ảnh quan sát rõ ràng, không bị méo mó.",
            "Chỉ cần kính trong suốt bất kỳ loại nào.",
        ),
        0,
        "Kính chắn gió ô tô bắt buộc là kính an toàn (kính dán nhiều lớp hoặc cường lực đạt chuẩn), không nứt vỡ cản trở tầm nhìn.",
    ),
    _q(
        102, "structure", False, _CAR_CLASSES,
        "Hệ thống chống bó cứng phanh (ABS) trên xe ô tô có tác dụng gì khi phanh gấp?",
        (
            "Giúp bánh xe không bị bó cứng trượt lê trên đường, nhờ đó người lái vẫn có thể đánh lái tránh chướng ngại vật trong khi đang phanh gấp.",
            "Làm xe dừng đứng ngay lập tức tại chỗ không cần quãng đường phanh.",
        ),
        0,
        "ABS nhấp nhả áp suất dầu phanh liên tục để bánh xe không bị khóa cứng, giúp xe vừa giảm tốc vừa giữ được khả năng đánh lái tránh né.",
    ),
    _q(
        103, "structure", False, _CAR_CLASSES,
        "Trên bảng đồng hồ táp-lô xe ô tô, khi đèn cảnh báo áp suất dầu bôi trơn động cơ (hình bình dầu nhỏ giọt) màu đỏ bật sáng trong khi xe đang chạy, người lái xe phải làm gì?",
        (
            "Tiếp tục chạy đến hết hành trình rồi kiểm tra sau.",
            "Nhanh chóng đưa xe vào lề đường an toàn, tắt máy và kiểm tra mức dầu động cơ hoặc gọi cứu hộ để tránh bó máy hỏng động cơ.",
        ),
        1,
        "Đèn báo áp suất dầu màu đỏ là cảnh báo khẩn cấp, phải dừng xe tắt máy ngay để tránh hư hỏng nghiêm trọng cho động cơ.",
    ),
    _q(
        104, "structure", False, _CAR_CLASSES,
        "Động cơ 4 kỳ thực hiện một chu trình sinh công gồm 4 kỳ theo đúng thứ tự nào?",
        (
            "Nạp -> Nén -> Nổ (cháy giãn nở sinh công) -> Xả.",
            "Nạp -> Nổ -> Nén -> Xả.",
            "Nén -> Nạp -> Xả -> Nổ.",
        ),
        0,
        "Chu trình động cơ đốt trong 4 kỳ diễn ra theo thứ tự: Kỳ 1 Nạp -> Kỳ 2 Nén -> Kỳ 3 Nổ (sinh công) -> Kỳ 4 Xả.",
    ),
    _q(
        105, "structure", False, _CAR_CLASSES,
        "Túi khí (Airbag) trang bị trên xe ô tô có tác dụng gì?",
        (
            "Thay thế hoàn toàn dây đai an toàn.",
            "Hạn chế va đập mạnh của đầu và ngực người ngồi vào vô-lăng, bảng táp-lô khi xảy ra va chạm mạnh (phát huy hiệu quả nhất khi kết hợp thắt dây đai an toàn).",
        ),
        1,
        "Túi khí chỉ bổ trợ cho dây đai an toàn để giảm chấn thương đầu và ngực khi va chạm; luôn phải thắt dây đai an toàn.",
    ),
    _q(
        106, "structure", False, _ALL_CLASSES,
        "Âm lượng của còi điện lắp trên ô tô (đo ở khoảng cách 2 mét tính từ đầu xe) theo quy chuẩn kỹ thuật phải đạt mức nào?",
        (
            "Không nhỏ hơn 90 dB(A) và không lớn hơn 115 dB(A).",
            "Trên 130 dB(A) càng to càng tốt.",
        ),
        0,
        "Quy chuẩn quy định âm lượng còi ô tô đo ở khoảng cách 2m phải nằm trong khoảng 90 dB(A) đến 115 dB(A).",
    ),

    # --- SIGN (Hệ thống biển báo đường bộ - mô tả đầy đủ bằng lời) ---
    _q(
        107, "sign", False, _ALL_CLASSES,
        "Biển báo hình tròn, viền đỏ, nền trắng, ở giữa có hình người đi xe đạp màu đen bị gạch chéo đỏ (biển P.110a 'Cấm xe đạp') có hiệu lực cấm loại xe nào?",
        (
            "Cấm xe đạp đi qua, vẫn cho phép xe đạp máy, xe gắn máy và mô tô đi vào.",
            "Cấm tất cả các loại xe hai bánh.",
        ),
        0,
        "Biển P.110a 'Cấm xe đạp' chỉ cấm xe đạp, không cấm xe gắn máy hay xe mô tô.",
    ),
    _q(
        108, "sign", False, _ALL_CLASSES,
        "Khi gặp biển báo hình tròn, viền đỏ, nền trắng không có hình vẽ bên trong (biển P.101 'Đường cấm'), những phương tiện nào không được phép đi vào?",
        (
            "Cấm tất cả các loại phương tiện (cơ giới và thô sơ) đi lại cả hai hướng, trừ các xe được ưu tiên theo quy định.",
            "Chỉ cấm xe ô tô tải và xe khách.",
        ),
        0,
        "Biển P.101 'Đường cấm' cấm tất cả phương tiện cơ giới và thô sơ đi vào cả hai hướng (trừ xe ưu tiên làm nhiệm vụ).",
    ),
    _q(
        109, "sign", False, _ALL_CLASSES,
        "Khi gặp biển báo hình tròn nền đỏ có gạch ngang màu trắng ở giữa (biển P.102 'Cấm đi ngược chiều'), người lái xe phải làm gì?",
        (
            "Cấm các loại xe (cơ giới và thô sơ) đi vào theo chiều đặt biển, trừ các xe được ưu tiên theo quy định.",
            "Chỉ cấm ô tô con đi vào.",
        ),
        0,
        "Biển P.102 'Cấm đi ngược chiều' cấm tất cả các xe đi vào theo chiều đặt biển (trừ xe ưu tiên).",
    ),
    _q(
        110, "sign", False, _ALL_CLASSES,
        "Khi gặp biển P.103a 'Cấm xe ô tô' (hình tròn, viền đỏ, nền trắng, hình ô tô con màu đen nằm chính giữa), xe mô tô hai bánh có được phép đi vào không?",
        (
            "Không được phép đi vào.",
            "Được phép đi vào bình thường.",
        ),
        1,
        "Biển Cấm ô tô (P.103a) cấm các loại ô tô (kể cả mô tô 3 bánh có thùng/xe lam), nhưng KHÔNG cấm xe mô tô 2 bánh và xe gắn máy.",
    ),
    _q(
        111, "sign", False, _ALL_CLASSES,
        "Biển P.106a 'Cấm xe ô tô tải' (hình tròn, viền đỏ, nền trắng, hình xe tải màu đen) có cấm xe ô tô con và xe khách đi vào không?",
        (
            "Có cấm tất cả ô tô.",
            "Không cấm ô tô con và ô tô chở khách; chỉ cấm xe ô tô tải (và máy kéo, xe máy chuyên dùng).",
        ),
        1,
        "Biển cấm xe lớn hơn thì không cấm xe nhỏ hơn: Cấm ô tô tải không cấm ô tô con và ô tô khách.",
    ),
    _q(
        112, "sign", False, _ALL_CLASSES,
        "Biển P.104 'Cấm xe mô tô' (hình tròn, viền đỏ, nền trắng, hình người ngồi trên xe mô tô màu đen) có cấm xe ô tô đi vào không?",
        (
            "Không cấm ô tô (chỉ cấm xe mô tô 2 bánh và 3 bánh; không cấm xe gắn máy dưới 50cc).",
            "Có cấm cả xe ô tô.",
        ),
        0,
        "Biển P.104 chỉ cấm mô tô (không cấm ô tô và không cấm xe gắn máy nếu không có biển cấm riêng).",
    ),
    _q(
        113, "sign", False, _ALL_CLASSES,
        "Biển báo hình bát giác (8 cạnh), nền đỏ, viền trắng, ở giữa có chữ 'STOP' màu trắng (biển R.122) yêu cầu người lái xe phải làm gì?",
        (
            "Giảm tốc độ nếu thấy đường vắng thì đi qua luôn.",
            "Bắt buộc mọi xe (kể cả xe được ưu tiên) phải dừng lại trước biển hoặc trước vạch ngang đường, chỉ được đi tiếp khi thấy bảo đảm an toàn.",
        ),
        1,
        "Biển STOP (R.122) buộc mọi xe phải DỪNG LẠI hẳn trước vạch dừng để quan sát trước khi đi tiếp.",
    ),
    _q(
        114, "sign", False, _ALL_CLASSES,
        "Biển báo hình tam giác lộn ngược (đỉnh hướng xuống dưới), viền đỏ, nền trắng (biển W.208 'Giao nhau với đường ưu tiên') báo hiệu điều gì?",
        (
            "Báo trước sắp đến nơi giao nhau với đường ưu tiên; người lái xe phải giảm tốc độ và nhường đường cho xe đi trên đường ưu tiên.",
            "Báo hiệu mình đang đi trên đường ưu tiên.",
        ),
        0,
        "Tam giác đỉnh hướng xuống (W.208) là biển 'Giao nhau với đường ưu tiên' — xe gặp biển này phải nhường đường.",
    ),
    _q(
        115, "sign", False, _ALL_CLASSES,
        "Biển báo hình thoi nền vàng, viền trắng và đen (biển I.401 'Bắt đầu đường ưu tiên') có ý nghĩa gì?",
        (
            "Báo hiệu bắt đầu đoạn đường ưu tiên; tại các nơi giao nhau không có CSGT hay đèn tín hiệu, các xe đi trên đường này được quyền ưu tiên qua nơi giao nhau.",
            "Báo hiệu hết đường ưu tiên.",
        ),
        0,
        "Hình thoi nền vàng (I.401) là 'Bắt đầu đường ưu tiên'. Khi có thêm gạch chéo đen ngang qua hình thoi (I.402) là 'Hết đường ưu tiên'.",
    ),
    _q(
        116, "sign", False, _ALL_CLASSES,
        "Biển báo hình tròn nền xanh lam, viền đỏ, có một gạch chéo màu đỏ (biển P.131a 'Cấm đỗ xe') khác với biển có hai gạch chéo đỏ tạo thành chữ X (biển P.130 'Cấm dừng xe và đỗ xe') như thế nào?",
        (
            "Biển 1 gạch chéo (P.131a) cấm đỗ xe nhưng vẫn được phép dừng xe tạm thời (lên xuống khách/bốc dỡ hàng nhanh); biển chữ X (P.130) cấm cả dừng xe lẫn đỗ xe.",
            "Cả hai biển đều cấm dừng xe và đỗ xe như nhau.",
        ),
        0,
        "1 gạch chéo đỏ: Cấm đỗ (được dừng tạm); 2 gạch chéo đỏ hình chữ X: Cấm cả dừng và đỗ.",
    ),
    _q(
        117, "sign", False, _ALL_CLASSES,
        "Biển báo hình tam giác đều viền đỏ, nền vàng, bên trong có hình hai mũi tên đen ngược chiều nhau (mũi tên hướng lên ở bên phải, mũi tên hướng xuống ở bên trái) báo hiệu điều gì?",
        (
            "Biển W.204 'Đường hai chiều': báo trước sắp đến đoạn đường có xe đi hai chiều chung.",
            "Biển báo đường một chiều.",
        ),
        0,
        "Tam giác vàng viền đỏ có 2 mũi tên ngược chiều là biển W.204 'Đường hai chiều'.",
    ),
    _q(
        118, "sign", False, _ALL_CLASSES,
        "Biển báo hình tam giác đều viền đỏ, nền vàng, bên trong có 3 mũi tên đen quay vòng tròn khép kín (biển W.206) báo hiệu điều gì?",
        (
            "Giao nhau chạy theo vòng xuyến.",
            "Đường trơn trượt.",
            "Cấm quay đầu xe.",
        ),
        0,
        "Biển W.206 hình tam giác vàng có 3 mũi tên vòng tròn báo trước 'Giao nhau chạy theo vòng xuyến'.",
    ),
    _q(
        119, "sign", False, _ALL_CLASSES,
        "Biển báo hình tròn nền xanh lam, bên trong có hình mũi tên màu trắng chỉ thẳng đứng hướng lên (biển R.301a 'Hướng đi phải theo') cho phép xe làm gì?",
        (
            "Các xe chỉ được đi thẳng (trừ xe được quyền ưu tiên theo quy định).",
            "Các xe được đi thẳng và rẽ phải.",
        ),
        0,
        "Biển hiệu lệnh R.301a mũi tên đi thẳng bắt buộc tất cả các xe chỉ được đi thẳng.",
    ),
    _q(
        120, "sign", False, _ALL_CLASSES,
        "Biển báo hình tròn, viền đỏ, nền trắng, ở giữa ghi số '60' màu đen (biển P.127 'Tốc độ tối đa cho phép') có ý nghĩa gì?",
        (
            "Cấm các loại xe cơ giới chạy với tốc độ vượt quá 60 km/h (trừ xe ưu tiên theo quy định).",
            "Bắt buộc chạy tối thiểu 60 km/h.",
        ),
        0,
        "Viền đỏ nền trắng ghi số 60 là tốc độ tối đa cho phép; nền xanh chữ trắng ghi số 60 (biển R.306) là tốc độ tối thiểu cho phép.",
    ),
    _q(
        121, "sign", False, _ALL_CLASSES,
        "Khi gặp biển báo hình chữ nhật đứng nền xanh lam, có hai mũi tên: mũi tên trắng đi lên bên phải (hướng đi của mình) và mũi tên đỏ hướng xuống bên trái (biển I.406 'Được ưu tiên qua đường hẹp'), xe nào được đi trước?",
        (
            "Xe theo chiều mũi tên màu trắng (chiều đi của mình) được quyền ưu tiên đi trước qua đoạn đường hẹp.",
            "Phải nhường đường cho xe đi ngược chiều.",
        ),
        0,
        "Trong biển chữ nhật nền xanh I.406, mũi tên trắng to hơn là hướng được ưu tiên đi trước qua đường hẹp. Ngược lại, biển tròn viền đỏ P.132 có mũi tên đỏ hướng đi của mình là phải nhường đường.",
    ),
    _q(
        122, "sign", False, _ALL_CLASSES,
        "Biển báo hình tròn nền trắng viền đỏ, ở giữa có hình ô tô màu đen vượt lên bên trái một ô tô màu đỏ (biển P.125 'Cấm vượt') áp dụng cho loại xe nào?",
        (
            "Cấm tất cả các loại xe cơ giới vượt nhau (kể cả xe được quyền ưu tiên nếu không đang làm nhiệm vụ), trừ xe mô tô 2 bánh và xe gắn máy được phép vượt xe khác khi đủ an toàn.",
            "Chỉ cấm xe đạp vượt xe máy.",
        ),
        0,
        "Biển P.125 'Cấm vượt' cấm tất cả các xe cơ giới vượt nhau (trừ xe mô tô 2 bánh và xe gắn máy được phép vượt khi đủ an toàn, và xe ưu tiên đang làm nhiệm vụ); còn riêng biển P.126 (hình xe tải đen vượt xe con đỏ) chỉ cấm ô tô tải có tải trọng >3,5 tấn vượt xe cơ giới khác.",
    ),
    _q(
        123, "sign", False, _ALL_CLASSES,
        "Biển báo hình tam giác đều viền đỏ, nền vàng, bên trong có hình tàu hỏa đầu máy hơi nước màu đen (biển W.211a) báo hiệu điều gì?",
        (
            "Giao nhau với đường sắt có rào chắn.",
            "Giao nhau với đường sắt KHÔNG có rào chắn.",
        ),
        1,
        "Tam giác vàng có hình hàng rào (W.210) là đường sắt CÓ rào chắn; tam giác vàng có hình đầu máy tàu hỏa (W.211a) là đường sắt KHÔNG có rào chắn.",
    ),
    _q(
        124, "sign", False, _ALL_CLASSES,
        "Biển báo hình vuông hoặc chữ nhật nền xanh lam, ở giữa có mũi tên màu trắng uốn hình chữ U quay đầu (biển I.409 'Chỗ quay xe') có ý nghĩa gì?",
        (
            "Chỉ dẫn vị trí được phép quay đầu xe (không cấm rẽ trái).",
            "Cấm quay đầu xe.",
        ),
        0,
        "Biển hình vuông/chữ nhật nền xanh có mũi tên trắng quay đầu chữ U là biển chỉ dẫn 'Chỗ quay xe'. Biển tròn viền đỏ gạch chéo mũi tên quay đầu (P.124a) mới là 'Cấm quay đầu xe'.",
    ),

    # --- SAHINH (Giải thế sa hình - mô tả bằng lời rõ ràng) ---
    _q(
        125, "sahinh", False, _ALL_CLASSES,
        "Sa hình 1: Tại một ngã tư đồng cấp không có đèn tín hiệu và không có biển báo ưu tiên, có 3 xe cùng lúc tới ngã tư: Xe tải đi thẳng (đã tiến qua vạch dừng vào giữa ngã tư), Xe con ở hướng bên phải xe tải đi thẳng, và Xe mô tô đối diện rẽ trái. Thứ tự các xe đi đúng quy tắc là gì?",
        (
            "Xe tải -> Xe con -> Xe mô tô.",
            "Xe con -> Xe tải -> Xe mô tô.",
            "Xe mô tô -> Xe tải -> Xe con.",
        ),
        0,
        "Bước 1 Sa hình: Xe tải đã vào giao lộ trước nên được đi đầu tiên; tiếp theo bên phải xe mô tô là xe con nên xe con đi trước, xe mô tô đi sau cùng.",
    ),
    _q(
        126, "sahinh", False, _ALL_CLASSES,
        "Sa hình 2: Tại ngã tư có các xe đi tới cùng lúc: Xe cứu thương (đang phát còi, đèn ưu tiên), Xe chữa cháy (đang phát còi, đèn ưu tiên), và Xe con đi thẳng trên đường có biển báo Đường ưu tiên. Thứ tự đi nào là đúng?",
        (
            "Xe chữa cháy -> Xe cứu thương -> Xe con.",
            "Xe con -> Xe chữa cháy -> Xe cứu thương.",
            "Xe cứu thương -> Xe chữa cháy -> Xe con.",
        ),
        0,
        "Theo thứ tự xe ưu tiên: Hỏa -> Quân -> Công -> Thương. Do đó Xe chữa cháy đi trước, sau đó đến Xe cứu thương, cuối cùng mới đến Xe con (dù đang trên đường ưu tiên).",
    ),
    _q(
        127, "sahinh", False, _ALL_CLASSES,
        "Sa hình 3: Tại ngã tư có Xe quân sự (đang phát tín hiệu ưu tiên) và Xe công an (đang phát tín hiệu ưu tiên) cùng đi tới một lượt, kết hợp với một Xe tải trên đường ưu tiên. Xe nào được quyền đi trước?",
        (
            "Xe quân sự đi trước (hoặc ngang hàng ưu tiên với công an theo thứ tự Hỏa - Quân - Công - Thương), tiếp theo là Xe công an, cuối cùng là Xe tải.",
            "Xe tải đi trước vì đang nằm trên đường ưu tiên.",
        ),
        0,
        "Theo bộ quy tắc chuẩn 600 câu: Hỏa -> Quân -> Công -> Thương. Xe quân sự đi trước Xe công an, rồi mới xét đến đường ưu tiên của Xe tải.",
    ),
    _q(
        128, "sahinh", False, _ALL_CLASSES,
        "Sa hình 4: Tại ngã tư không có vòng xuyến và không có đèn tín hiệu: hướng Nam có Xe khách đang nằm trên đường có biển Đường ưu tiên (I.401) muốn rẽ trái; hướng Tây có Xe tải nằm trên đường không ưu tiên (gặp biển W.208 Giao nhau với đường ưu tiên) muốn đi thẳng; hướng Bắc (đối diện Xe khách) có Xe con đang nằm trên đường ưu tiên đi thẳng. Thứ tự đi đúng là gì?",
        (
            "Xe con -> Xe khách -> Xe tải.",
            "Xe tải -> Xe con -> Xe khách.",
            "Xe khách -> Xe con -> Xe tải.",
        ),
        0,
        "Xe con và Xe khách cùng nằm trên đường ưu tiên nên xét hướng đi: Xe con đi thẳng được đi trước Xe khách rẽ trái; Xe tải nằm trên đường không ưu tiên đi sau cùng.",
    ),
    _q(
        129, "sahinh", False, _ALL_CLASSES,
        "Sa hình 5: Tại ngã tư đồng cấp không có biển báo ưu tiên và không có vòng xuyến, có 3 xe tới cùng lúc: Xe tải ở đường phía Bắc đi thẳng, Xe mô tô ở đường phía Đông rẽ phải, Xe con ở đường phía Nam đi thẳng. Biết phía Tây đường trống không có xe nào. Thứ tự đi đúng là gì?",
        (
            "Xe mô tô -> Xe con -> Xe tải (theo quy tắc bên phải không vướng: phía bên phải của Xe mô tô là hướng Tây trống nên Xe mô tô đi trước; sau đó bên phải Xe con trống nên Xe con đi; Xe tải đi sau cùng).",
            "Xe tải -> Xe con -> Xe mô tô.",
            "Xe con -> Xe tải -> Xe mô tô.",
        ),
        0,
        "Khi mọi đường đồng cấp: xét 'Bên phải không vướng' (hướng Tây trống). Xe mô tô (từ Đông) có bên phải là hướng Tây trống -> đi 1; sau đó Xe con có bên phải (hướng Đông) vừa giải phóng -> đi 2; Xe tải đi 3.",
    ),
    _q(
        130, "sahinh", False, _ALL_CLASSES,
        "Sa hình 6: Tại giao lộ có biển báo 'Nơi giao nhau chạy theo vòng xuyến' (W.206). Xe tải đang chạy bên trong vòng xuyến (bên trái xe con) và Xe con đang tiến tới chuẩn bị nhập vào vòng xuyến. Xe nào phải nhường đường?",
        (
            "Xe con chuẩn bị vào vòng xuyến phải nhường đường cho Xe tải đang đi đến từ bên trái trong vòng xuyến.",
            "Xe tải phải nhường cho Xe con từ bên phải.",
        ),
        0,
        "Có biển báo đi theo vòng xuyến: phải nhường đường cho xe đi đến từ bên TRÁI (xe đang ở trong vòng xuyến).",
    ),
    _q(
        131, "sahinh", False, _ALL_CLASSES,
        "Sa hình 7: Tại ngã tư có đèn tín hiệu giao thông: làn ngoài cùng bên trái có đèn mũi tên màu xanh chỉ rẽ trái đang sáng, đồng thời đèn tròn chính phía trên đang màu ĐỎ. Xe con đứng ở làn bên trái bật xi-nhan rẽ trái, còn Xe tải đứng ở làn giữa đi thẳng. Xe nào được phép đi?",
        (
            "Chỉ có Xe con ở làn rẽ trái được phép đi theo hướng mũi tên xanh; Xe tải đi thẳng phải dừng lại trước vạch dừng vì đèn tròn chính màu đỏ.",
            "Cả hai xe đều phải dừng lại.",
            "Cả hai xe đều được đi.",
        ),
        0,
        "Đèn phụ mũi tên xanh bật sáng cho phép xe đi theo đúng hướng mũi tên ở làn tương ứng, dù đèn chính đang màu đỏ.",
    ),
    _q(
        132, "sahinh", False, _ALL_CLASSES,
        "Sa hình 8: Tại ngã tư đồng cấp, hai xe đối diện nhau cùng đến ngã tư trên đường ưu tiên ngang hàng: Xe mô tô đi thẳng và Xe con muốn rẽ trái (không có xe nào khác). Xe nào được quyền đi trước?",
        (
            "Xe mô tô đi thẳng được quyền đi trước; Xe con rẽ trái phải nhường đường cho xe đi thẳng ngược chiều.",
            "Xe con rẽ trái đi trước vì là ô tô lớn hơn.",
        ),
        0,
        "Theo thứ tự hướng đi ưu tiên (Rẽ phải -> Đi thẳng -> Rẽ trái), xe đi thẳng được đi trước xe rẽ trái ngược chiều.",
    ),
    _q(
        133, "sahinh", False, _ALL_CLASSES,
        "Sa hình 9: Tại ngã tư có CSGT đứng giữa giao lộ giang ngang hai tay, hai làn bên phải và bên trái của CSGT có Xe con và Xe mô tô, còn phía trước mặt CSGT có Xe tải đang dừng dù phía trước mặt Xe tải có biển báo 'Đường ưu tiên'. Xe nào được phép đi?",
        (
            "Xe con và Xe mô tô ở bên phải và bên trái CSGT được phép đi; Xe tải phía trước mặt CSGT bắt buộc phải dừng lại (hiệu lệnh CSGT cao hơn biển báo).",
            "Xe tải được đi vì đang trên đường ưu tiên.",
        ),
        0,
        "Hiệu lệnh của người điều khiển giao thông (CSGT) có hiệu lực cao nhất, vượt trên đèn tín hiệu và biển báo.",
    ),
    _q(
        134, "sahinh", False, _CAR_CLASSES,
        "Sa hình 10: Trên đoạn đường có hai làn xe cùng chiều, vạch phân làn ở giữa là vạch trắng nét đứt, bên phải có biển báo R.412 chỉ dẫn làn trong cùng bên trái dành riêng cho xe ô tô con và làn bên phải dành cho xe tải/xe khách. Nếu xe con muốn vượt xe con khác cùng chạy ở làn trái nhưng phía trước làn phải thoáng, xe con có được phép chuyển sang làn xe tải để đi qua rồi quay lại không?",
        (
            "Không được phép vì làn bên phải có biển R.412 quy định dành riêng cho xe tải/xe khách; xe con đi vào làn đó là sai làn.",
            "Được phép chạy thoải mái vào làn xe tải để vượt phải.",
        ),
        0,
        "Khi có biển R.412 phân làn theo loại phương tiện, mỗi loại xe phải đi đúng làn đường quy định, không được lấn sang làn dành riêng cho loại xe khác.",
    ),
]


def normalize_license_class(license_class: Any = "B2") -> str:
    raw_in = str(license_class) if license_class is not None else "B2"
    raw = raw_in.strip().upper().replace("HẠNG", "").replace("HANG", "").strip()
    if raw in EXAM_STRUCTURES:
        return raw
    m = re.search(r"\b(A1|A2|B1|B2|C1|A|B|C|D|E)\b", raw)
    if m:
        return m.group(1)
    return "B2"


def get_questions_for_class(license_class: str = "B2") -> list[dict[str, Any]]:
    cls = normalize_license_class(license_class)
    matched = [q for q in QUESTIONS if cls in q["classes"]]
    return matched if matched else QUESTIONS
