# Primary study | vn-research-1

The primary recipe is `pilot-v1`. Run `generate DIR --primary`. It validates each record before export and during independent replay. Use `--primary-control` for the paired ablation. Earlier fixtures can still reproduce invalid combinations. Keep them in separate directories.

## Closed structural scope

| Vehicle | Layout | Family | Series | Sequence |
| --- | --- | --- | --- | --- |
| Car | single or double | civil-2025 | one civil letter | five |
| Motorcycle | double | civil-2025 | two civil letters | five |
| Motorcycle | double | ordinary-2020 | one of 19 letters excluding A followed by 1 through 9 | five |

The [2020 rules](https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2020/6/31631/31758-1-2020703-70458-2020-tt-bca.pdf) and a [historical series comparison](https://thuvienphapluat.vn/chinh-sach-phap-luat-moi/vn/ho-tro-phap-luat/tu-van-phap-luat/56504/bien-so-xe-may-dinh-danh-cap-cho-xe-ca-nhan-co-2-chu-cai) inform only the former motorcycle subset from 50 to below 175 cc. No displacement is inferred from the artwork. The [2023 transition](https://xaydungchinhsach.chinhphu.vn/toan-van-thong-tu-24-2023-tt-bca-quy-dinh-ve-cap-thu-hoi-dang-ky-bien-so-xe-co-gioi-119230712221629971.htm) acknowledges older short numbers. That cannot establish that an arbitrary modern header accepts a three-digit tail.

For the modern subset see [Article 37](https://xaydungchinhsach.chinhphu.vn/mau-sac-seri-ky-hieu-bien-so-xe-cua-co-quan-to-chuc-ca-nhan-tu-01-01-2025-119241225071905346.htm), [Appendix 04](https://congbao.cdnchinhphu.vn/CongBaoCP/VanBan/2024/11/43337/53056-1-20241341-134279-2024-tt-bca.pdf#page=29), the [13 and 51/2025 amendment chain](https://vanban.chinhphu.vn/?docid=214486&pageid=27160) and the [subsequent registration updates](../REFERENCES.md). These are dated research categories. Administrative changes and locality tables are outside the validator.

Each record has a settings.format object with vehicle, layout, family, series, sequence, version, purpose, research_id, slot and null region. A synthetic slot occupies two positions. The study asserts no locality, allocation, availability or legal validity. The 20-letter set is defined in profiles.LETTERS. The numeric tail excludes all zeroes. The display groups three digits then a dot then two. A single row separates the car header with a dash. A motorcycle separates slot and series with a dash. Two rows use a newline. Transcripts drop punctuation. Negative fixtures are confined to tests/test_formats.py. Unsupported families fail closed.

The seed permutes eight slots and stratifies letters and numeric columns with equal design weights. These are coverage choices. Each parent appears twice. The eight scenes are tied to specific layouts and tiers. Do not estimate traffic frequency, font effects or real accuracy. Count independent parents before interpreting position counts. The vocabulary retains unused legacy classes for compatibility.

## Background ablation

The [atlas](../ATTRIBUTION.md) supplies eight synthetic vehicle contexts with empty mounts. Fixed quadrilaterals tie the face to each vehicle. Both arms reuse the same glyph rasterizer, random stream, projected support, camera model and synthetic footer. Only the surround changes, including local lamp spill. The comparison uses the legacy procedural background on the new geometry, not a replay of the rejected identifiers. Matched views share IDs and cannot be merged. The reference review uses no copied pixels. No real-data or recognition evaluation was run.
