# Research notes and sources

See the [VNLP adapter notes](docs/VNLP.md) for the pinned public description, access restrictions and limits of the local format. The [case study](docs/CASE_STUDY.md) links implementation observations to historical revisions.

## Vietnam registration context

Reviewed 27 December 2026. The following primary sources give context for interpreting research labels. This is a selective history of civil registration, not a compliance guide or a complete legal consolidation.

| Period | Regulatory context and implications |
|---|---|
| 2020–2023 | [Circular 24/2023/TT-BCA](https://chinhphu.vn/default.aspx?classid=1&docid=208348&pageid=27160&typegroupid=6) took effect on 15 August 2023 and replaced the procedure under Circular 58/2020. The [signed text](https://datafiles.chinhphu.vn/cpp/files/vbpq/2023/7/24-bca.signed.pdf) describes owner-linked management and transitions for existing registrations. Datasets may span multiple issuance periods. |
| 2025 framework | [Law 36/2024/QH15, Articles 35–39](https://xaydungchinhsach.chinhphu.vn/toan-van-luat-trat-tu-an-toan-giao-thong-duong-bo-119240909105718285.htm) covers registration, categories of plates, owner-linked management with exceptions and auctions. [Circular 79/2024/TT-BCA](https://vanban.chinhphu.vn/?classid=1&docid=211945&pageid=27160&typegroupid=6) took effect on 1 January 2025, governing issue and withdrawal of registration certificates and plates. An observed string is not a permanent vehicle identity. |
| 2025 changes | The [consolidated Ministry rules](https://xaydungchinhsach.chinhphu.vn/van-ban-hop-nhat-thong-tu-quy-dinh-ve-cap-thu-hoi-chung-nhan-dang-ky-xe-bien-so-xe-co-gioi-xe-may-chuyen-dung-119251114070809667.htm) incorporate Circulars 13 and 51 of 2025. [Circular 51](https://vanban.chinhphu.vn/?docid=214486&pageid=27160) took effect on 1 July, revising registration jurisdiction and the local code schedule. Avoid treating a historical locality table as a timeless label dictionary. |
| 2026 updates | See the [consolidated law](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/55-vbhn-vpqh.pdf) and [Circular 37/2026/TT-BCA](https://xaydungchinhsach.chinhphu.vn/toan-van-thong-tu-so-37-2026-tt-bca-ve-dang-ky-kiem-dinh-phuong-tien-119260429143832445.htm), effective 8 June 2026, on registration and inspection changes including electronic records. The [Ministry's published procedure listing](https://bocongan.gov.vn/media/bca-media/library-20261218163056-7329e402-d1dc-448b-af75-a8e5b2062944-q-4685.pdf#page=4) also identifies Circular 62/2026 on administrative simplification. |

### Gallery v3 scope

The archived gallery models two ordinary white-background use cases. [Circular 79/2024, Article 37 and Appendix 04](https://congbao.cdnchinhphu.vn/CongBaoCP/VanBan/2024/11/43337/53056-1-20241341-134279-2024-tt-bca.pdf#page=29) and [QCVN 08:2024/BCA](https://datafiles.chinhphu.vn/cpp/files/vbpq/2024/12/81-bca.pdf#page=9) inform the reading order. Long cars have a two-digit slot followed by one letter, a dash and a five-digit sequence split 3+2 by a period. Motorcycles use two digits, a dash and two letters above the same numeric grouping. The sampler draws from the ordinary 20-letter set and excludes an all-zero sequence.

The 17 fictional slot pairs in [profiles.py](vn_lpr/profiles.py) are deliberately outside the [domestic locality table in Circular 51/2025, Appendix 02](https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2025/6/45356/57302-1-2025887-88851-2025-tt-bca.pdf#page=4). The restricted pool only covers five first digits. Do not use this small recipe to estimate real prefix frequencies or train a locality classifier. Recheck the table before expanding the vocabulary. The [2023 transition provisions](https://xaydungchinhsach.chinhphu.vn/toan-van-thong-tu-24-2023-tt-bca-quy-dinh-ve-cap-thu-hoi-dang-ky-bien-so-xe-co-gioi-119230712221629971.htm) discuss older three- and four-digit registrations. [Motorcycle series also changed in 2023](https://xaydungchinhsach.chinhphu.vn/tu-15-8-seri-bien-so-xe-may-cap-cho-xe-ca-nhan-co-2-chu-cai-11923082122483385.htm). Label the era separately when auditing mixed collections. Older sequences, special series, other colors and short car plates are outside this recipe.

The alpha deliberately omits issue checking, real registration records, official security features, physical dimensions and fabrication templates. Its marked images use fictional strings and cannot establish regulatory conformity.

## Real dataset options

| Candidate | Scope and conditions |
|---|---|
| [VNLP](https://github.com/fict-labs/VNLP#dataset-access) | The authors describe approximately 37,300 Vietnamese samples including both row layouts. Noncommercial research access requires contacting the authors. Prefer this domain for an independent study if permission is obtained. Verify the specific annotation release and whether related captures can be grouped. |
| [UFPR-ALPR](https://web.inf.ufpr.br/vri/databases/ufpr-alpr/license-agreement/) | Restricted noncommercial academic research for qualifying researchers. Brazilian imagery could probe a shift in acquisition conditions, with different typography and conventions. Respect the agreement and keep related frames together. |
| [Vietnam License plate Ver1](https://universe.roboflow.com/datnguyentan/vietnam-license-plate-ver1) | The project page indicates CC BY 4.0 and object detection. Check image provenance, privacy, attribution obligations and the exact export. Detection boxes do not imply OCR ground truth. |

No access request, download or approval is implied. A dataset license and the lawful handling of personal information are separate questions. Keep evaluation inputs outside the checkout. The scorer requires the operator to supply provenance and confirm permission. It does not determine eligibility.

## Methods

- [Gupta, Vedaldi and Zisserman, CVPR 2016](https://arxiv.org/abs/1604.06646) discuss synthetic scene text and geometry-aware composition. This project independently renders text, a procedural background and a common mask transform.
- [Tobin et al., 2017](https://arxiv.org/abs/1703.06907) investigate domain randomization. The alpha varies viewpoint, light, sampling, blur and codec severity under explicit seeds. Coverage of these settings alone does not prove transfer.
- [OpenCV geometric transforms](https://docs.opencv.org/4.x/da/d54/group__imgproc__transform.html) and the [Ultralytics detection format](https://docs.ultralytics.com/datasets/detect/) inform projected ordinal masks and normalized boxes. Replay checks class order, visible support, integer edges and agreement with the YOLO rows. Verify clipping and masks visually as well.
- [OCR-D evaluation](https://ocr-d.de/en/spec/ocrd_eval.html) describes edit distance and OCR quality measures. The CLI uses exact string match and pooled character error rate over Unicode code points. It performs no implicit normalization. A detector's average precision cannot substitute for full-string recognition performance.
- [Implementation lineage and resource rights](ATTRIBUTION.md) lists the historical repositories. No result from those projects is presented as an alpha benchmark.

For the current local pilot including short cars and separate historical series, see [versioned format scope](docs/PILOT.md).
