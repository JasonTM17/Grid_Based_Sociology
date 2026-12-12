/**
 * Editable 15-slide STING–PAPI defense presentation, authored with @oai/artifact-tool.
 * Matches the upgraded 15-slide visual specification implemented in slides_author.py.
 * Evidence comes from build_slides.py --data-only. No source results are changed.
 * The optional Artifact authoring path requires a runtime that provides that
 * package. The Python entry point supports slides_author.py and the portable snapshot.
 */
import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const args = Object.fromEntries(process.argv.slice(2).reduce((pairs, value, i, all) => {
  if (value.startsWith('--')) pairs.push([value.slice(2), all[i + 1]]);
  return pairs;
}, []));
if (!args.data || !args.output) throw new Error('Usage: build_slides.mjs --data evidence.json --output deck.pptx [--render-dir directory]');
const packageRoot = process.env.ARTIFACT_NODE_MODULES || process.env.CODEX_PRIMARY_RUNTIME_NODE_MODULES;
let artifact;
try {
  artifact = packageRoot
    ? await import(pathToFileURL(path.join(packageRoot, '@oai/artifact-tool/dist/artifact_tool.mjs')).href)
    : await import('@oai/artifact-tool');
} catch (error) {
  throw new Error('Artifact authoring requires a runtime with @oai/artifact-tool. Use slides_author.py or the portable Python build.', { cause: error });
}
const { Presentation, PresentationFile } = artifact;
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const d = JSON.parse(await fs.readFile(args.data, 'utf8'));
const ppt = Presentation.create({ slideSize: { width: 1280, height: 720 } });
const FONT = 'Arial';
const C = { navy: '#0F2B46', teal: '#146F78', blue: '#127EA1', orange: '#B9562A', gold: '#B17E20', gray: '#566574', light: '#F3F6F8', line: '#D7E0E7', ink: '#1B2834', white: '#FFFFFF', paleBlue: '#E9F2F8', paleTeal: '#E8F4F2' };
const dec = (v, n = 3) => Number(v).toFixed(n).replace('.', ',').replace('-', '−');
const pct = (v, n = 1) => `${(Number(v) * 100).toFixed(n).replace('.', ',')}%`;
const pStr = (v) => (Number(v) < 1e-4 ? Number(v).toExponential(2).replace('.', ',') : Number(v).toFixed(4).replace('.', ','));
const none = { style: 'solid', fill: 'none', width: 0 };
const axisText = { typeface: FONT, fontSize: '16pt', color: C.gray };
const notes = (slide, prose, files = [], links = []) => {
  slide.speakerNotes.text = `${prose}\n\nNguồn kiểm chứng:\n${files.concat(links).join('\n')}`;
};
function text(slide, name, value, x, y, w, h, size = 26, color = C.ink, bold = false, align = 'left') {
  const box = slide.shapes.add({ name, geometry: 'textbox', position: { left: x, top: y, width: w, height: h }, fill: 'none', line: none });
  box.text = String(value);
  box.text.style = { typeface: FONT, fontSize: size, color, bold, alignment: align, verticalAlignment: 'top', autoFit: 'none', wrap: 'square', insets: 0 };
  return box;
}
function card(slide, name, x, y, w, h, fill) {
  return slide.shapes.add({ name, geometry: 'rect', position: { left: x, top: y, width: w, height: h }, fill, line: { style: 'solid', fill: C.line, width: 1 } });
}
function picture(slide, relPath, x, y, w, h) {
  return slide.images.add({ path: path.join(ROOT, relPath), left: x, top: y, width: w, height: h });
}
function slide(title) {
  const s = ppt.slides.add();
  s.background.fill = C.white;
  text(s, 'title', title, 60, 44, 1160, 90, 44, C.navy, true);
  return s;
}
function paragraph(s, name, title, body, x, y, w, h, size = 26) {
  text(s, name + '-title', title, x, y, w, 44, size + 2, C.teal, true);
  text(s, name + '-body', body, x, y + 48, w, h - 48, size);
}
function table(s, name, values, x, y, widths, heights, fontSize = 24) {
  const rows = values.length, columns = widths.length;
  const t = s.tables.add({ rows, columns, left: x, top: y, width: widths.reduce((a, b) => a + b, 0), height: heights.reduce((a, b) => a + b, 0), columnWidths: widths, values: values.map(row => row.map(String)) });
  t.name = name;
  t.borders.assign({ style: 'solid', fill: C.line, width: 1 });
  for (let r = 0; r < rows; r++) {
    t.rows[r].height = heights[r];
    for (let c = 0; c < columns; c++) {
      const cell = t.getCell(r, c);
      cell.fill = r === 0 ? C.teal : r % 2 === 0 ? C.light : C.white;
      cell.text.style = { typeface: FONT, fontSize, color: r === 0 ? C.white : C.ink, bold: r === 0, verticalAlignment: 'middle', alignment: c === 0 ? 'left' : 'center', insets: { left: 14, right: 14, top: 10, bottom: 10 }, autoFit: 'none', wrap: 'square' };
    }
  }
  return t;
}
function chart(s, type, name, config) {
  const c = s.charts.add(type, { chartFill: C.white, chartLine: none, plotAreaFill: C.white, plotAreaLine: none, titlePlacement: 'none', ...config });
  c.name = name;
  c.xAxis.textStyle = axisText;
  c.yAxis.textStyle = axisText;
  return c;
}

// 01. Cover. Keep the authors and supervisor exactly as supplied.
{
  const s = ppt.slides.add(); s.background.fill = C.navy;
  text(s, 'course', 'ĐỒ ÁN MÔN HỌC MÁY', 72, 70, 1100, 45, 26, '#D6B86D', true);
  text(s, 'title', 'Phân cụm dựa trên lưới STING', 72, 148, 1100, 120, 68, C.white, true);
  text(s, 'subtitle', 'Phân tích PAPI 2011–2024\ntrên hai chỉ tiêu quản trị', 72, 282, 1120, 98, 36, '#E0EAF3');
  text(s, 'goals', 'Thuật toán gốc: Wei Wang, Jiong Yang & Richard R. Muntz (VLDB 1997) · https://www.vldb.org/conf/1997/P186.PDF\nCải tiến số học STING · 8D Quantile/CLIQUE · Conformal 90% · Suy luận Bảng CR1/FDR', 72, 415, 1120, 85, 22, C.white);
  text(s, 'group', 'Nhóm 15   Chủ đề 6', 72, 514, 1080, 42, 28, '#D6B86D', true);
  text(s, 'authors', 'Nguyễn Tiến Sơn (24110054)\nTrần Thị Ngọc Quyên (24110051)', 72, 566, 680, 82, 25, C.white);
  text(s, 'supervisor', 'GVHD\nThS. Lê Minh Tân', 874, 566, 330, 80, 25, C.white);
  notes(s, 'Thưa thầy và các bạn, nhóm 15 trình bày cài đặt STING và ứng dụng trên PAPI. Mục tiêu là giải thích cơ chế, kiểm tra kết quả phân cụm và tạo bảng mô tả hỗ trợ rà soát. Phần gán điểm đã quan sát năm 2024 được tách khỏi thí nghiệm dự báo điểm năm 2024.', ['reports/Nhom15_BaoCao_STING_PAPI.docx', 'notebooks/Nhom15_STING_PAPI.ipynb']);
}
// 02. Data, 6-step preprocessing audit & sensitivity.
{
  const s = slide('Dữ liệu PAPI, tiền xử lý 6 bước & kiểm chứng độ nhạy');
  const pr = d.preprocessing;
  text(s, 'sample', `${d.panel_rows} dòng × ${d.panel_columns} cột · 63 tỉnh × 14 năm. Đủ hai chỉ tiêu: ${d.all_complete_n} dòng; thiếu: 13 dòng (22 ô).`, 60, 138, 1160, 40, 25, C.teal, true);
  text(s, 'feature-heading', 'Hai chỉ tiêu & Tiền xử lý Test → Decide', 60, 190, 545, 34, 23, C.teal, true);
  table(s, 'features', [['Mã', 'Ý nghĩa chỉ tiêu (PAPI 2011–2024)'], ['4.2', 'Kiểm soát tham nhũng trong cung ứng dịch vụ công'], ['6.1', 'Y tế công lập']], 60, 240, [80, 460], [48, 76, 54], 21);
  table(s, 'preproc-audit', [
    ['Bước kiểm định', 'Quyết định bảo toàn dữ liệu'],
    ['Dedup & mã 0', `0/882 trùng · ${pr.zero_to_nan} ô 0→NaN · Giữ ${String(pr.total_missing).replace(/\B(?=(\d{3})+(?!\d))/g, '.')} ô thiếu`],
    ['Scale & |z|>3', `${pr.scale_flagged}/37 cờ nhảy · Giữ ${pr.outliers_train2d}/808 |z|>3 (xóa → nhiễu ${pr.drop_outlier_noise})`],
    ['Độ nhạy B/C vs A', `|Δ CV| ≤ ${pr.max_abs_delta} < cv_std(A) (Ridge, LR, GNB)`],
  ], 60, 434, [168, 372], [46, 56, 58, 56], 16.5);
  text(s, 'protocol-heading', 'Phân tách chặt theo thời gian', 640, 190, 580, 34, 23, C.teal, true);
  table(s, 'protocol', [['Giai đoạn', 'Vai trò trong pipeline'], ['Đến 2020', 'Sàng lọc đặc trưng, fit cấu hình ứng viên'], ['2021–2022', 'Chọn cấu hình STING & CV hồi quy/phân loại'], ['2011–2023', 'Fit lại lưới 808 dòng (và nhánh 8D ≤ 2023)'], ['2024', 'Giữ scaler & lưới; gán 61 dòng / đánh giá 59 tỉnh']], 640, 240, [172, 408], [54, 72, 68, 66, 76], 22);
  text(s, 'train-only', 'StandardScaler chỉ fit trên tập huấn luyện ở từng bước; hoàn toàn không nội suy ô thiếu.', 640, 594, 580, 62, 21, C.navy, true);
  notes(s, 'Slide 2 hợp nhất dữ liệu PAPI (882×41) với quy trình 6 bước PREPROCESSING_PIPELINE và bằng chứng kiểm định trong preprocessing_audit.csv & preprocessing_sensitivity.csv: 0/882 dòng trùng khóa; 109 ô điểm 0 quy về NaN (giữ nguyên 4.649/32.634 ô thiếu); đối chiếu Mendeley 756 khóa / 5.118 giá trị có max |diff| = 0.0; xóa 7 điểm |z|>3 trên train 2011–2023 làm co biên min/max của lưới đều STING khiến tỷ lệ nhiễu vọt từ 19,6% lên 24,6%, nên quyết định giữ nguyên. Thử nghiệm thay dropna bằng SimpleImputer(median) (biến thể B) hay TrainFoldWinsorizer (C) chỉ tạo |Δ CV| ≤ 0,015 (< cv_std của A là 0,056–0,130).', ['data/processed/papi_panel_v1_LOCKED.csv', 'reports/crosscheck_mendeley.md', 'src/preprocessing.py', 'results/preprocessing_audit.csv', 'results/preprocessing_sensitivity.csv', 'notebooks/Nhom15_TienXuLy_PAPI.ipynb'], ['https://papi.org.vn/', 'https://doi.org/10.17632/wbk42j9wc8.1']);
}
// 03. Mechanism: native table is an editable count grid, not decoration.
{
  const s = slide('Cơ chế, công thức và cải tiến thuật toán STING');
  paragraph(s, 'steps', 'Biến thể STING (Wang, Yang & Muntz, 1997)', '1. fit() dựng lưới phân cấp L tầng và lưu n, μ, s, min, max theo ô.\n2. cluster() giữ ô có n ≥ min_count và dùng DFS nối các ô dày chung cạnh.\n3. predict() tra ô của điểm mới. Ô thưa, ô rỗng và ngoài miền nhận nhãn −1.', 55, 130, 695, 146, 17.5);
  card(s, 'math-box', 55, 251, 695, 200, C.paleBlue);
  const math = text(s, 'math-body', [
    'Công thức chính',
    '• Chỉ số ô   cⱼ(x) = clip(⌊(xⱼ − lⱼ)/Δⱼ⌋, 0, R − 1)',
    '• Gộp ô cha   n = ∑ nᵢ,   μ = ∑ nᵢμᵢ / n',
    '  s² = ∑ nᵢ[sᵢ² + (μᵢ − μ)²] / n',
    '• Truy vấn   P₁ = ∏ Pⱼ,   p_any = −expm1(n·log1p(−P₁))',
    '  Mở nhánh khi p_any ≥ 1 − confidence',
    '• Kề d chiều   ‖c − c′‖∞ = 1 và ‖c − c′‖₁ ≤ k',
    '  Số láng giềng nội miền   ∑ C(d, r) · 2ʳ với 1 ≤ r ≤ k',
  ].join('\n'), 70, 260, 665, 182, 19.5, C.ink);
  math.text.get('Công thức chính').bold = true;
  card(s, 'custom-box', 55, 462, 695, 150, C.paleTeal);
  const contribution = text(s, 'custom-body', [
    'Đóng góp của Nhóm 15',
    '• Kẹp chỉ số ô để giữ điểm đúng cận trên bounds_max_.',
    '• Dùng log1p và expm1 để tránh làm tròn xác suất về 0.',
    '• Tra ô con bằng child_map, sinh ô kề bằng combinations.',
    '• Tách fit, cluster và predict để gán trên lưới đã dựng.',
    '• Mở rộng đa chiều với QuantileSTING và SubspaceCLIQUE.',
  ].join('\n'), 70, 470, 665, 135, 18.5, C.navy);
  contribution.text.get('Đóng góp của Nhóm 15').bold = true;
  text(s, 'toy-title', 'Ví dụ lưới 3 × 3 (mc = 3, kề cạnh)', 775, 130, 445, 32, 21.5, C.teal, true);
  const t = table(s, 'toy-grid', [[4, 3, 0], [1, 0, 4], [0, 0, 3]], 795, 172, [115, 115, 115], [66, 66, 66], 28);
  for (let r = 0; r < 3; r++) for (let c = 0; c < 3; c++) {
    const cell = t.getCell(r, c); const a = (r === 0 && c < 2), b = (c === 2 && r > 0);
    cell.fill = a ? C.paleTeal : b ? C.paleBlue : C.light;
    cell.text.style = { typeface: FONT, fontSize: 28, bold: a || b, color: a ? C.teal : b ? C.blue : C.gray, alignment: 'center', verticalAlignment: 'middle', insets: 10 };
  }
  text(s, 'toy-result', '2 cụm × 7 điểm (A, B), 1 điểm nhãn −1\nKề góc chéo (0,1)−(1,2) không nối cụm', 775, 382, 445, 58, 17.5);
  text(s, 'implementation', 'PAPI 2D · Lưới 16 × 16 (L=3, f=4), min_count = 5.\nÁnh xạ từng trục xⱼ về [0, R−1], giữ bất biến\nz-score 869/869 ô và tắt mặc định significance_z.', 775, 456, 445, 142, 17.5, C.navy, true);
  text(s, 'synthetic', `Giả lập 240 điểm: ARI = ${dec(d.synthetic_ari)} · ${d.synthetic_clusters} cụm tách biệt · ${d.synthetic_noise}/240 điểm nhãn −1.`, 55, 620, 1165, 36, 19.5, C.teal, true);
  const { train_n, validation_n, rows: [three, five, eight] } = d.min_count_comparison;
  notes(s, `Bài gốc dùng lưới phân cấp và thống kê ô để truy vấn. Nhóm cài đặt thêm kẹp biên, ổn định phép tính xác suất và tách bước dựng lưới, nối ô dày và gán điểm mới. Với P₁ = 10⁻¹⁸ và n = 10¹⁸, phép tính trực tiếp float64 cho 0. Dùng log1p và expm1 cho 0,6321205588285577. Ở minh họa 3 × 3, hai vùng đều có bảy điểm và chỉ chạm góc.\nChọn cấu hình trên ${train_n} quan sát học và ${validation_n} quan sát kiểm tra. Ngưỡng 5 phủ ${five.covered_validation}/${validation_n} và dẫn đầu lượt dò đã công bố với ${dec(five.score, 4)}. Ngưỡng 8 phủ ${eight.covered_validation}/${validation_n} và trượt bộ lọc. Ngưỡng 3 là phép tính bổ sung, phủ ${three.covered_validation}/${validation_n} và đạt ${dec(three.score, 4)}. Cụm lớn nhất ở ngưỡng 3 có ${three.largest_cluster} điểm, so với ${five.largest_cluster} ở ngưỡng 5.`, ['src/sting.py', 'src/high_dim.py', 'scripts/common/midterm_clustering.py', 'notebooks/Nhom15_STING_PAPI.ipynb', 'scripts/analysis/predict_sweep.py', 'results/predict_config_search.csv'], ['https://www.vldb.org/conf/1997/P186.PDF', 'https://doi.org/10.1145/276305.276314']);
}
// 04. Historical reference distribution.
{
  const s = slide('Một cụm lớn chiếm ưu thế trong dữ liệu lịch sử');
  chart(s, 'bar', 'reference-sizes', {
    position: { left: 60, top: 170, width: 750, height: 380 }, categories: ['Nhãn −1', 'Cụm 0', 'Cụm 1', 'Cụm 2'],
    series: [{ name: 'Số quan sát', values: ['-1', '0', '1', '2'].map(k => d.reference_counts[k]), fill: C.teal, points: [{ idx: 0, fill: C.gray }] }],
    hasLegend: false, barOptions: { direction: 'bar', grouping: 'clustered', gapWidth: 70 },
    xAxis: { visible: true, majorGridlines: null },
    yAxis: { visible: true, min: 0, max: 700, majorUnit: 100, numberFormatCode: '0', majorGridlines: { style: 'solid', fill: C.line, width: 1 } },
    dataLabels: { showValue: true, position: 'outEnd', textStyle: { typeface: FONT, fontSize: '20pt', bold: true, color: C.ink } }
  });
  const clustered = d.reference_counts['2'] + d.reference_counts['1'] + d.reference_counts['0'];
  text(s, 'dominance', pct(d.reference_counts['2'] / clustered), 865, 170, 350, 98, 72, C.teal, true);
  text(s, 'dominance-detail', `${d.reference_counts['2']}/${clustered} quan sát\nđã vào cụm thuộc Cụm 2`, 865, 278, 350, 105, 29);
  text(s, 'noise-detail', `${d.reference_counts['-1']}/${d.reference_n} quan sát (${pct(d.reference_counts['-1'] / d.reference_n)})\nnhận nhãn −1`, 865, 433, 350, 103, 27);
  text(s, 'meaning', 'Ba nhãn cụm chưa cho thấy ba nhóm cân bằng hoặc ba cấp chất lượng quản trị.', 60, 593, 1155, 66, 29, C.navy, true);
  notes(s, 'Lưới tham chiếu fit trên 808 quan sát đủ hai chỉ tiêu trong 2011–2023. Cụm 0 có 5, Cụm 1 có 16 và Cụm 2 có 629 quan sát; 158 nhận -1.', ['results/predict_all_years.csv', 'results/predict_summary.md', 'models/predict_config.json']);
}
// 05. Same-sample comparison and affine invariance.
{
  const s = slide('Đối chứng 5 thuật toán & Bootstrap 200');
  table(s, 'comparison', [['Phương pháp', 'Số cụm', 'Nhãn −1 / 808', 'Silhouette / 631'], ...d.comparison.map(r => [r.method, r.clusters, `${dec(r.noise_pct, 1)}%`, dec(r.silhouette)])], 55, 142, [440, 170, 260, 290], [66, 73, 73, 73], 24);
  text(s, 'shared', `Silhouette dùng mẫu giao ${d.shared_n} điểm. DB và CH tính trên tập đã vào cụm của từng phương pháp.`, 55, 504, 1170, 38, 20.5, C.navy, true);
  const pc = d.post_clustering;
  const ms = v => Number(v).toFixed(1).replace('.', ',');
  const dot = v => String(v).replace(/\B(?=(\d{3})+(?!\d))/g, '.');
  const list = values => (values.length === 1 ? values[0] : values.slice(0, -1).join(', ') + ' và ' + values[values.length - 1]);
  const fastestBy = algo => Object.entries(pc.fastest).filter(([, a]) => a === algo).map(([n]) => dot(n));
  text(s, 'post_cluster', `Đánh giá sau phân cụm trên 808 điểm gốc, mỗi thuật toán chỉ tính trên số điểm nó gán vào cụm — Silhouette STING ${dec(pc.silhouette['STING (đóng băng)'])} · K-Means k=2 ${dec(pc.silhouette['K-Means k=2'])} · DBSCAN ${dec(pc.silhouette['DBSCAN eps=0.2'])}; ARI / NMI so với phân hoạch STING: K-Means k=2 ${dec(pc.ari['K-Means k=2'])} / ${dec(pc.nmi['K-Means k=2'])} · DBSCAN ${dec(pc.ari['DBSCAN eps=0.2'])} / ${dec(pc.nmi['DBSCAN eps=0.2'])}.`, 55, 548, 1170, 56, 19);
  text(s, 'affine', `Thí nghiệm toàn kỳ: ${d.same_cells}/869 điểm giữ nguyên ô STING sau z-score · Truy vấn top-down giảm 79,6%–82,8% số ô thăm.`, 55, 614, 1170, 36, 20, C.teal, true);
  text(s, 'ablation_efficiency', `Ablation: hạ ngưỡng ô dày 5 → 3 điểm cho ${pc.lower_threshold_in}/${pc.holdout_n} tỉnh vào cụm, dùng tầng 1 cho ${pc.level_one_in}/${pc.holdout_n} (cấu hình đầy đủ ${pc.baseline_in}/${pc.holdout_n}).\nHiệu năng: DBSCAN nhanh nhất ở ${list(fastestBy('DBSCAN'))} điểm (${ms(pc.total_ms['808'].DBSCAN)} ms so với ${ms(pc.total_ms['808'].STING)} ms của STING); STING nhanh nhất ở ${list(fastestBy('STING'))} điểm.`, 55, 656, 1170, 58, 17.5, C.navy);
  notes(s, `Ba thuật toán fit cùng 808 quan sát chuẩn hóa. Mẫu giao ${d.shared_n} loại những điểm STING hoặc DBSCAN gán -1. Phân tích sâu 2D (sting_2d_deep_dive.py) xác nhận: dịch pha lưới 16×16 giữ ARI TB = 0,6565 (đồng thuận 2024 >= 88,5%); kề 8 hướng gộp k=3→1 (ARI=0,9087) còn Elip Mahalanobis 2D Conformal phủ 98,3% (thu gọn 23,5% diện tích vs Bonferroni).`, ['src/sting.py', 'scripts/common/midterm_clustering.py', 'scripts/analysis/sting_2d_deep_dive.py', 'results/sting_2d_deep_dive.csv', 'results/metrics.csv']);
}
// 06. Observed 2024 coordinates and the complete descriptive handoff table.
{
  const s = slide('Quan sát 2024 và bảng mô tả 63 tỉnh');
  text(s, 'observed-count', '48 / 61 tỉnh đủ điểm vào vùng dày. 12 ở ô thưa, 1 ở ô rỗng và 2 thiếu điểm.', 60, 137, 1160, 55, 28, C.teal, true);
  const members = key => {
    const names = new Set(d.groups.find(group => group.key === key).names);
    return d.stakeholders.filter(row => names.has(row.province_vi));
  };
  const [core, high, low] = ['core', 'high_side', 'low_61'].map(members);
  const series = [[core, 'Trong vùng dày', C.teal, 'circle'], [high, 'Ngoài vùng, điểm cao', C.blue, 'diamond'], [low, 'Ngoài vùng, 6.1 thấp', C.orange, 'square']].map(([rows, name, color, symbol]) => ({ name, xValues: rows.map(r => Number(r.sd_4_2.toFixed(6))), values: rows.map(r => Number(r.sd_6_1.toFixed(6))), xValuesFormatCode: '0.000000', valuesFormatCode: '0.000000', marker: { symbol, size: 7, fill: color, line: { style: 'solid', fill: color, width: 1 } }, line: none }));
  chart(s, 'scatter', 'observed-2024', { position: { left: 45, top: 200, width: 560, height: 369 }, series, scatterOptions: { style: 'marker' }, hasLegend: false, xAxis: { min: 1.75, max: 2.35, majorUnit: 0.1, numberFormatCode: '0.00', title: { text: '4.2  Kiểm soát tham nhũng', textStyle: axisText }, majorGridlines: { style: 'solid', fill: C.line, width: 1 } }, yAxis: { min: 1.6, max: 2.25, majorUnit: 0.1, numberFormatCode: '0.00', title: { text: '6.1  Y tế công lập', textStyle: axisText }, majorGridlines: { style: 'solid', fill: C.line, width: 1 } } });
  const names = { core: '● Trong vùng dày', high_side: '◆ Ngoài vùng dày,\nphía điểm cao', low_61: '■ Ngoài vùng dày,\nđiểm 6.1 thấp', missing: 'Thiếu dữ liệu 2024' };
  const t = table(s, 'groups', [['Nhóm mô tả', 'Tỉnh', 'Trung vị\n4.2', 'Trung vị\n6.1'], ...d.groups.map(g => [names[g.key], g.n, g.median_42 === null ? '—' : dec(g.median_42), g.median_61 === null ? '—' : dec(g.median_61)])], 640, 206, [262, 70, 124, 124], [60, 67, 83, 83, 64], 24);
  for (const [row, color] of [[1, C.teal], [2, C.blue], [3, C.orange], [4, C.gray]]) t.getCell(row, 0).text.style = { typeface: FONT, fontSize: 24, color, bold: true, alignment: 'left', verticalAlignment: 'middle', insets: { left: 14, right: 14, top: 10, bottom: 10 }, autoFit: 'none', wrap: 'square' };
  const fence = dec(d.threshold_61, 4);
  text(s, 'fence', `Ngoài vùng dày, nhóm 6.1 thấp có 6.1 < ${fence}. Nhóm phía điểm cao có 6.1 ≥ ${fence} và 4.2 ≥ ${dec(d.core_median_42, 4)}.`, 60, 586, 1160, 39, 23, C.navy, true);
  text(s, 'scope', `Mốc nội bộ tính từ 48 tỉnh trong vùng dày. Trong số đó, ${d.core_lower_n} tỉnh cũng có 6.1 dưới ngưỡng.`, 60, 628, 1160, 37, 23);
  notes(s, 'Nhóm đưa điểm đã quan sát năm 2024 qua lưới khớp đến hết 2023. Trong 61 tỉnh đủ điểm, 48 vào Cụm 2, 12 ở ô thưa và Quảng Ninh ở ô rỗng. Hai tỉnh thiếu dữ liệu là Vĩnh Phúc và Tiền Giang.', ['results/papi_observed_grid_2024.csv', 'results/stakeholder_province_summary_2024.csv', 'scripts/analysis/stakeholder_summary.py', 'models/sting_predict_scaler.json', 'data/processed/external_gso_grdp_63.csv']);
}
// 07. Transition matrix and one auditable example.
{
  const s = slide('Dịch chuyển 2023–2024 trên cùng lưới');
  table(s, 'transition', [['2023 / 2024', 'Trong vùng dày', 'Ngoài vùng dày'], ['Trong vùng dày', ...d.transitions[0]], ['Ngoài vùng dày', ...d.transitions[1]]], 60, 165, [224, 190, 190], [65, 82, 82], 25);
  const movedOut = d.stakeholders.filter(row => row.cluster_2023 === 2 && row.cluster === -1);
  const under = movedOut.filter(row => row.sd_6_1 < d.threshold_61).length;
  text(s, 'transition-count', `${movedOut.length} tỉnh rời vùng dày, ${d.transitions[1][0]} tỉnh đi vào`, 60, 421, 604, 52, 30, C.teal, true);
  text(s, 'transition-split', `Trong ${movedOut.length} tỉnh rời vùng, ${movedOut.length - under} tỉnh ở phía điểm cao và ${under} tỉnh có 6.1 dưới mốc nội bộ.`, 60, 474, 604, 76, 25);
  text(s, 'transition-limit', 'Đọc điểm từng trục và ngưỡng số điểm trước khi diễn giải thay đổi nhãn.', 60, 573, 604, 72, 24, C.gray);
  text(s, 'trace-title', 'Truy vết Lạng Sơn', 708, 160, 512, 45, 29, C.teal, true);
  const [earlier, latest] = d.trace;
  table(s, 'trace', [['Năm', 'Điểm 4.2 / 6.1', 'Ô lưới', 'Số điểm\ntham chiếu'], ...d.trace.map(r => [r.year, `${dec(r.x)} / ${dec(r.y)}`, `(${r.cell.join(', ')})`, r.count])], 708, 222, [82, 176, 108, 146], [66, 64, 64], 23);
  const axisExamples = [latest.x, latest.y].map((score, i) => `${['4.2', '6.1'][i]}   ⌊(${dec(score)} − ${dec(d.grid_raw_lo[i])}) / ${dec(d.grid_raw_step[i], 4)}⌋ = ${latest.cell[i]}`);
  text(s, 'trace-example', `Tính ô năm ${latest.year} (số làm tròn)`, 708, 443, 512, 40, 24, C.teal, true);
  text(s, 'trace-calculation', axisExamples.join('\n'), 708, 485, 512, 73, 24);
  const minCount = d.config.sting.min_count;
  text(s, 'trace-rule', `${earlier.count} < ${minCount} → nhãn −1   ·   ${latest.count} ≥ ${minCount} → Cụm ${latest.label}`, 708, 577, 512, 51, 24, C.navy, true);
  notes(s, `Ma trận có tổng ${d.transition_n}: 43 giữ vùng dày, 7 rời vùng dày, 5 từ ngoài vào và 4 vẫn ngoài. Lạng Sơn chuyển từ (13, 9) count=2 lên (12, 10) count=12 năm 2024.`, ['src/sting.py', 'results/predict_all_years.csv', 'results/papi_observed_grid_2024.csv', 'scripts/common/papi_pred_common.py']);
}
// 08. Forecasting + balanced C3/C1 classifiers.
{
  const s = slide('Dự báo điểm cải thiện MAE nhưng bỏ sót vùng rìa');
  const score = (target, method) => d.forecast.scores.find(r => r.target === target && r.method === method);
  table(s, 'forecast-scores', [['Chỉ tiêu', 'MAE Ridge', 'MAE giữ 2023', 'RMSE Ridge', 'RMSE giữ 2023'], ...['sd_4_2', 'sd_6_1'].map((f, i) => [i === 0 ? '4.2' : '6.1', dec(score(f, 'forecast').mae, 4), dec(score(f, 'carry').mae, 4), dec(score(f, 'forecast').rmse, 4), dec(score(f, 'carry').rmse, 4)])], 60, 148, [160, 250, 250, 250, 250], [56, 62, 62], 24);
  const rg = d.rigor_summary;
  const cb = Object.fromEntries(d.course_baselines.map(row => [row.model, row]));
  const nb = cb['gaussian naive bayes'];
  const sup = d.supervised_summary;
  const grid = d.forecast.grid.find(row => row.method === 'forecast');
  const outside = d.forecast.actual_outside;
  const predictedInside = grid.n - grid.out_correct - grid.false_out;
  text(s, 'recall-value', `${grid.out_correct} / ${outside}`, 60, 326, 520, 58, 50, C.orange, true);
  text(s, 'recall-label', `tỉnh ngoài vùng dày được nhận diện.\nBỏ sót ${grid.missed_out}/${outside} tỉnh. ${predictedInside}/${grid.n} dự báo vào vùng dày.\nĐộ đúng cân bằng ${dec(grid.balanced_zone_accuracy, 3)}.`, 60, 388, 560, 102, 19);
  text(s, 'auc-value', `AUC ${dec(d.forecast.scenario_auc)}`, 655, 326, 565, 58, 50, C.teal, true);
  text(s, 'auc-label', `Hồi cứu thăm dò từ ${d.forecast.scenario_count} cặp phần dư Ridge.\nMô hình phân loại C3 (Platt) đạt ROC-AUC ${dec(rg.cal_rf_ho_auc, 3)}.`, 655, 388, 565, 102, 19);
  card(s, 'clf-panel', 55, 502, 1170, 156, C.paleTeal);
  text(s, 'classification-scope', `Phân loại vùng lưới STING (CV expanding 2017–2022; giữ holdout 2024 n=59 ngoài tuning):\n• Baseline học phần (6 model): GaussianNB CV ${dec(nb.value_cv)} (HO F1 ${dec(nb.holdout_macro_f1)}); KNN ${dec(cb.knn.value_cv)}; SVM-RBF ${dec(cb['svm (rbf)'].value_cv)}; LR ${dec(cb['logistic regression'].value_cv)}; DT ${dec(cb['decision tree'].value_cv)}; RF gốc ${dec(cb['random forest'].value_cv)}.\n• Cân bằng lớp: C3 RF (balanced) CV macro-F1 ${dec(sup.rf_bal_cv)} (HO ${pct(sup.rf_bal_acc)} / F1 ${dec(sup.rf_bal_f1)}); C1 LR (balanced) ${dec(sup.lr_bal_cv)} (HO ${pct(sup.lr_bal_acc)} / ${dec(sup.lr_bal_f1)}).\n• Nested CV 2018–2022 (Exp A): tinh chỉnh theo năm kéo RF cân bằng còn ${dec(rg.ncv_rf_f1, 3)} (lạc quan +${dec(rg.ncv_rf_opt, 4)}), thấp hơn GaussianNB cố định (${dec(rg.ncv_nb_f1, 3)}).`, 72, 510, 1136, 144, 18, C.navy);
  notes(s, `Ridge dự báo hai chỉ tiêu cho ${grid.n} tỉnh có đủ dữ liệu đối chiếu. Khi đặt hai điểm dự báo lên lưới, mô hình nhận diện ${grid.out_correct}/${outside} tỉnh ngoài vùng dày và bỏ sót ${grid.missed_out}/${outside}. Ridge hai đích α=1,0 (n=738) cho MAE 6.1 là 0,0641. Slide 9 trình bày bài toán đơn đích 6.1 với Ridge α=0,1 (n=740, MAE 0,0640). AUC 0,816 thuộc phân tích kịch bản sai số của Ridge hai đích. ROC-AUC 0,705 thuộc mô hình phân loại C3 hiệu chỉnh Platt. C3/C1 đạt macro-F1 CV 0,524 / 0,486. Riêng Nested CV, RF cân bằng đạt 0,480 và GaussianNB đạt 0,556.`, ['results/papi_forecast_2024.json', 'results/supervised_metrics.csv', 'results/course_supervised_baselines.csv', 'results/rigor_nested_cv.csv', 'results/rigor_classification_calibration.csv']);
}
// 09. Deep Regression (17 Configs), Conformal 90% & E3.
{
  const s = slide('Hồi quy 17 cấu hình 6.1, Conformal 90% & Backtest E3');
  const reg = d.regression_deep, rg = d.rigor_summary, sp = d.spatial;
  text(s, 'reg-head', 'Đối chiếu 17 cấu hình hồi quy 6.1 (train 740, α=0,1)', 55, 136, 580, 32, 21, C.teal, true);
  table(s, 'reg-table', [
    ['Cấu hình / Cơ chế', 'CV R²', 'Holdout MAE (R²)'],
    ['Giữ nguyên năm trước (baseline)', dec(reg.carry_cv_r2, 4), `${dec(reg.carry_ho_mae, 4)} (${dec(reg.carry_ho_r2, 3)})`],
    ['AR(1) OLS (chỉ dùng 6.1 năm t)', dec(reg.ar1_cv_r2, 4), `${dec(reg.ar1_ho_mae, 4)} (${dec(reg.ar1_ho_r2, 3)})`],
    ['Ridge 8 đặc trưng (chính thức)', dec(reg.ridge_cv_r2, 4), `${dec(reg.ridge_ho_mae, 4)} (${dec(reg.ridge_ho_r2, 3)})`],
    ['Sai phân Δ6.1 = y(t+1)−y(t) Ridge', dec(reg.delta_cv_r2, 4), `${dec(reg.delta_ho_mae, 4)} (${dec(reg.delta_ho_r2, 3)})`],
    ['Panel FE (63 tỉnh, Ridge + OH)', dec(reg.panel_fe_cv_r2, 4), `${dec(reg.panel_fe_ho_mae, 4)} (${dec(reg.panel_fe_ho_r2, 3)})`],
    ['Ablation Ridge (7F, bỏ 6.1)', dec(reg.ablation_cv_r2, 4), `${dec(reg.ablation_ho_mae, 4)} (${dec(reg.ablation_ho_r2, 3)})`],
  ], 55, 172, [295, 130, 155], [40, 39, 39, 39, 39, 39, 41], 16.5);
  card(s, 'reg-box', 55, 458, 580, 202, C.paleTeal);
  text(s, 'reg-findings', `Phát hiện cơ chế, suy luận cặp, Conformal & W7:\n• VIF 4.1–4.3 = 3,76–5,00 (κ = 5,09); Ridge vượt carry trên OOF (n=366, Wilcoxon p = ${dec(reg.wilcoxon_oof_p, 4)}, CR1 63 tỉnh p = ${dec(rg.cr1_rc_p, 4)}, WCR = ${dec(rg.wcr_rc_p, 4)}); lag-1 r₁ = ${dec(rg.lag1_r, 3)} (p = ${dec(rg.lag1_p, 4)}).\n• Conformal 90% (±${dec(reg.conf90_rad, 4)}): phủ 56/59 (94,9%). Theo cận dưới <1,7848, 4/28 tỉnh được gắn cờ thuộc nhóm ngoài vùng dày có 6.1 thực <1,8791. W2 rộng ${dec(rg.rw2_w, 4)} (phủ ${pct(rg.rw2_cov)}).\n• Cửa sổ W7 (Exp E): MAE Ridge ${dec(rg.w7_ridge_mae, 4)} (R² ${dec(rg.w7_ridge_r2, 3)}) / EN ${dec(rg.w7_en_mae, 4)} (${dec(rg.w7_en_r2, 3)}); E3 thắng 4/6 năm; Moran's I = ${dec(sp.resid_i, 4)} (p = ${dec(sp.resid_p, 4)}).`, 70, 465, 552, 190, 14.8, C.ink);
  picture(s, 'results/figs/regression_diagnostics_deep.png', 648, 138, 578, 520);
  notes(s, 'Slide 9 đối chiếu 17 cấu hình hồi quy 6.1: Δ6.1 Ridge CV R² 0,2732, Ridge vượt carry trên OOF theo Wilcoxon (p=0,01939) & CR1 (p=0,00191), Conformal 90% phủ 56/59. Cận dưới <1,7848 chọn 28 tỉnh, trong đó 4 ca ngoài vùng dày có 6.1 thực <1,8791. Rolling W2 rộng 0,2437, Rolling W7 EN MAE 0,0589, E3 thắng 4/6 năm và Moran I phần dư −0,0431 (p=0,7930).', ['scripts/supervised/regression_deep_analysis.py', 'results/regression_deep_analysis.csv', 'results/regression_conformal_2024.csv', 'results/figs/regression_diagnostics_deep.png', 'results/future_work_backtest.csv', 'results/rigor_regression_inference_conformal.csv', 'results/rigor_regime_and_sting_bench.csv']);
}
// 10. High-Dim Robustness -> QuantileSTING & Subspace CLIQUE.
{
  const s = slide('Độ bền số chiều: Từ loãng lưới đến STING đa chiều');
  const hd = d.high_dim, rg = d.rigor_summary;
  text(s, 'hd-head', 'Điểm nghẽn lưới đều & Giải pháp Quantile / CLIQUE', 55, 136, 575, 32, 21.5, C.teal, true);
  table(s, 'robustness', [
    ['Cấu hình đối chiếu', 'k', 'Nhiễu', 'Silh.', 'Phủ 2024'],
    ['PCA(2) d1–d6 / 8D đều (gốc)', '1 / 3', '6,2 / 60,5%', '— / 0,297', 'toàn kỳ'],
    ['8D d1–d8 đều mc=2 (OFAT)', '2', '10,9%', '−0,089', 'toàn kỳ'],
    ['8D Quant. mc=4 (toàn kỳ)', String(hd.d8q4_k), pct(hd.d8q4_noise), `+${dec(hd.d8q4_sil, 3)}`, 'toàn kỳ'],
    ['8D Quant. mc=5 (≤23→24)', String(hd.d8q5_k), pct(hd.d8q5_noise), `+${dec(hd.d8q5_sil, 3)}`, pct(hd.d8q5_ho)],
    ['8D sàng Quant. mc=7 (≤23→24)', String(hd.q7_k), pct(hd.q7_noise), `+${dec(hd.q7_sil, 3)}`, pct(hd.q7_ho)],
    ['CLIQUE 5D đều / 4D Quantile', `${hd.cu5_k} / ${hd.cq4_k}`, `${pct(hd.cu5_noise, 0)} / ${pct(hd.cq4_noise)}`, `${dec(hd.cu5_sil, 3)} / ${dec(hd.cq4_sil, 3)}`, `${pct(hd.cu5_ho, 0)} / ${pct(hd.cq4_ho, 0)}`],
  ], 55, 172, [226, 48, 114, 102, 90], [38, 40, 40, 40, 40, 40, 44], 15);
  card(s, 'hd-box', 55, 474, 580, 186, C.paleBlue);
  text(s, 'hd-takeaway', `Vì sao lưới đều 8D thất bại, hiệu năng Top-Down & giữ chuẩn 2D:\n• Thang thưa 16ᵈ (f=4 lv=2 mc=5): nhiễu nhảy ${pct(hd.d2_f4_noise)} (d=2) → ${pct(hd.d3_f4_noise)} (d=3) → 100% (d=4, 65.536 ô); 0/28 cặp có cụm lớn nhất ≤90% số điểm đã vào cụm.\n• Truy vấn top-down (Exp E): giảm ${pct(rg.td_prune_lo)}–${pct(rg.td_prune_hi)} số ô thăm (nhanh ${dec(rg.td_spd_lo, 2)}–${dec(rg.td_spd_hi, 2)}×, lưới 16²–64²); significance_z tắt mặc định.\n• Giữ bản chính 2D (3/4/5/2): Quantile trên 2D 16×16 cắt nát vùng lõi lên ${pct(hd.q2d_noise)} nhiễu (Silh. ${dec(hd.q2d_sil, 3)}).`, 70, 480, 552, 174, 16.5, C.navy);
  picture(s, 'results/figs/high_dim_sting_analysis.png', 648, 138, 578, 520);
  notes(s, 'Slide 10 đặt cạnh nhau bảng robustness gốc (PCA k=1, 8D 60,5% nhiễu, mc=2 sil −0,089) với toàn bộ nghiên cứu STING đa chiều không rò rỉ 2024: QuantileSTING hạ nhiễu 8D còn 44,7% (Silh +0,161), mc=5 phủ 42,6%, CLIQUE tìm không gian con 5D (59%) / 4D (87,4%), Exp E query_top_down (cắt nhánh theo confidence Gaussian CDF) giảm 79,6–82,8% số ô thăm trên hai hộp nhỏ (nhanh 1,50–1,92×) và bật significance_z chỉ tăng nhiễu nên tắt mặc định, nhưng 2D vẫn giữ lưới đều 3/4/5/2 (Quantile gây 49,0% nhiễu).', ['results/robustness.csv', 'src/high_dim.py', 'scripts/analysis/high_dim_sting.py', 'results/high_dim_sting.csv', 'results/rigor_regime_and_sting_bench.csv']);
}
// 11. External Validation + Year-FE CR1 Comparison.
{
  const s = slide('Đối chiếu nguồn ngoài PAPI & Giới hạn gộp');
  const e = d.external_checks, pi = d.panel_inf;
  table(s, 'external', [
    ['Nguồn / giai đoạn', 'n (KW / CR1)', 'p gộp (Kruskal)', 'p Year-FE CR1\n(Cụm 2 so với −1)', 'Diễn giải mô tả'],
    ['PCI 2011–2022', `${e.pci_n} / ${pi['2d_pci_n_cr1']}`, pStr(e.pci_p), pStr(pi['2d_pci_cr1']), 'Trung vị Cụm 2 / −1 là 62,16 / 59,16.\nChưa đủ bằng chứng sau hiệu chỉnh.'],
    ['GRDP/người 2018–2024', `${e.grdp_n} / ${pi['2d_grdp_n_cr1']}`, pStr(e.grdp_p), pStr(pi['2d_grdp_cr1']), 'Khác biệt mô tả giữa nhóm,\nchưa đạt ngưỡng 5% dưới CR1'],
    ['Điểm y tế ODM 2020', `${e.odm_n} / —`, pStr(e.odm_p), '—', `Chưa có bằng chứng khác biệt.\n${e.odm_zero_count} tỉnh không có điểm ODM ghi nhận.`],
    ['Nghèo GSO 2012–2024', `${e.poverty_n} / ${pi['2d_pov_n_cr1']}`, `${dec(e.poverty_raw_p)} (thô)`, pStr(pi['2d_pov_cr1']), `Trừ median năm KW p=${dec(e.poverty_demeaned_p, 6)}\nHiệu ứng ANOVA ${e.poverty_eta_note.split(' (')[0].replace('.', ',').replace('eta²', 'η²')}`],
  ], 55, 148, [252, 118, 168, 224, 408], [62, 86, 86, 88, 90], 20);
  text(s, 'external-limit', `PCI · Wald bốn nhóm sau hiệu chỉnh năm có F = ${dec(pi['2d_pci_waldf'], 4)}, p = ${pStr(pi['2d_pci_waldp'])}.\nKiểm định gộp xem các dòng tỉnh–năm như độc lập. CR1 tính đến các quan sát lặp theo tỉnh.`, 55, 584, 1170, 74, 22, C.navy, true);
  notes(s, `PCI có ${e.pci_n} dòng trong Kruskal–Wallis bốn nhóm. Year-FE CR1 so sánh Cụm 2 với nhãn −1 trên ${pi['2d_pci_n_cr1']} dòng và cho β = ${dec(pi['2d_pci_b'])}, p = ${pStr(pi['2d_pci_cr1'])}. Kiểm định Wald đồng thời bốn nhóm sau hiệu chỉnh năm cho F = ${dec(pi['2d_pci_waldf'], 4)}, p = ${pStr(pi['2d_pci_waldp'])}. Cả hai phép kiểm định đã hiệu chỉnh đều chưa đủ bằng chứng về khác biệt PCI ở mức 5%. GRDP có p CR1 = ${pStr(pi['2d_grdp_cr1'])} và p TWFE = ${pStr(pi['2d_grdp_tw'])}. Nghèo có p CR1 = ${pStr(pi['2d_pov_cr1'])}.`, ['results/external_validation.csv', 'results/external_validation.md', 'results/poverty_validation.csv', 'results/panel_inference.csv', 'results/panel_inference.md']);
}
// 12. Panel Inference (CR1 / TWFE), Holm/BH/BY FDR & Spatial Moran's I.
{
  const s = slide('Suy luận bảng CR1 / TWFE, FDR & Moran\'s I');
  const pi = d.panel_inf, sp = d.spatial;
  text(s, 'inf-head', 'Year-FE CR1 vs Two-Way FE & Kiểm soát đa kiểm định', 55, 136, 575, 32, 21, C.teal, true);
  table(s, 'panel-inf-table', [
    ['Nhánh · Biến ngoài', 'Naive thô', 'Year-FE CR1 (β, p)', 'TWFE · Holm (3 / 6)'],
    ['STING 2D · PCI (n=726)', pStr(pi['2d_pci_raw']), `${dec(pi['2d_pci_b'])} (${pStr(pi['2d_pci_cr1'])})`, `TW ${pStr(pi['2d_pci_tw'])}`],
    ['8D Quant. mc=7 · PCI (411)', pStr(pi.hd_pci_raw), `${dec(pi.hd_pci_b)} (${pStr(pi.hd_pci_cr1)})`, `${dec(pi.hd_pci_tw)} · ${dec(pi.hd_pci_holm)} / ${dec(pi.hd_pci_holm_g)}`],
    ['8D wy-z mc=7 · PCI (415)', pStr(pi.wy_pci_raw), `${dec(pi.wy_pci_b)} (${pStr(pi.wy_pci_cr1)})`, `TW ${dec(pi.wy_pci_tw, 4)}`],
    ['8D Quant. · GRDP (201) / Nghèo (393)', `${dec(pi.hd_grdp_raw)} / ${pStr(pi.hd_pov_raw)}`, `${dec(pi.hd_grdp_b, 2)} (${dec(pi.hd_grdp_cr1)})\n${dec(pi.hd_pov_b, 2)} (${dec(pi.hd_pov_cr1)})`, `TW ${dec(pi.hd_grdp_tw)} / ${dec(pi.hd_pov_tw)}\nHolm 6: ${dec(pi.hd_grdp_holm_g)}`],
  ], 55, 174, [212, 106, 134, 128], [44, 52, 52, 52, 62], 15.5);
  card(s, 'inf-box', 55, 450, 580, 210, C.paleTeal);
  text(s, 'inf-notes', `Kết luận suy luận, Sàng lọc 383 KGC & Chẩn đoán không gian 2024:\n• Thăm dò 383 KGC PCI (KW): ${pi.sub_naive} naive (<0,05) → ${pi.sub_bh} BH-FDR 5% · ${pi.sub_by} BY · ${pi.sub_holm} Holm.\n• Kiểm soát 6 phép & TWFE: 8D mc=7 đạt CR1 (p = ${pStr(pi.hd_pci_cr1)}, WCR = ${dec(pi.hd_pci_wcr, 4)}) và Holm nhánh 8D (${dec(pi.hd_pci_holm, 4)}), chưa đạt Holm 6 phép (${dec(pi.hd_pci_holm_g, 4)}); TWFE p = ${dec(pi.hd_pci_tw, 4)}.\n• Moran I theo kề Queen: 6.1 quan sát (61 tỉnh) I = +${dec(sp.obs61_i, 4)} (p = ${pStr(sp.obs61_p)}). Trên 59 tỉnh, dự báo Ridge I = +${dec(sp.pred_i, 4)} (p = ${pStr(sp.pred_p)}) và phần dư I = ${dec(sp.resid_i, 4)} (p = ${pStr(sp.resid_p)}).`, 70, 456, 552, 198, 14.8, C.ink);
  picture(s, 'results/figs/panel_inference_diagnostics.png', 648, 138, 578, 520);
  notes(s, 'Slide 12 là trụ cột suy luận bảng: FWL + CR1 + WCR Bootstrap (B=1.999) giữ PCI ở 8D Quantile mc=7 (p=0,0156, WCR=0,0185, Holm nhánh 0,0468, Holm 6 phép 0,0937, TWFE p=0,3420 chưa bác bỏ 0; GRDP CR1=0,075 / TWFE=0,108; Nghèo CR1=0,104 / TWFE=0,725; Holm 6=0,331), sàng lọc thăm dò 383 phép thử trên 223 bộ đặc trưng giữ 117 BH-FDR 5% và Moran\'s I phần dư Ridge chưa phát hiện tự tương quan 5% (p=0,7930).', ['scripts/analysis/panel_inference.py', 'results/panel_inference.csv', 'results/panel_inference.md', 'results/figs/panel_inference_diagnostics.png', 'tests/test_panel_inference.py']);
}
// 13. Descriptive findings tied back to the clustering output (2024).
{
  const s = slide('Thống kê và nhận xét kết quả 2024');
  const [core, high, low, missing] = d.groups;
  const names = ['Trong vùng dày (Cụm 2)', 'Ngoài vùng dày, điểm cao', 'Ngoài vùng dày, 6.1 dưới mốc', 'Thiếu dữ liệu'];
  table(s, 'reported-groups', [['Nhóm mô tả', 'Số tỉnh', 'Tỉ lệ'], ...d.groups.map((g, i) => [names[i], g.n, pct(g.share)])], 60, 181, [300, 100, 119], [60, 65, 70, 70, 62], 25);
  const total = d.groups.reduce((sum, group) => sum + group.n, 0);
  text(s, 'report-denominator', `Tỉ lệ tính trên ${total} tỉnh.\n${total - missing.n} tỉnh đủ cả hai điểm quan sát.`, 60, 537, 519, 85, 25, C.navy);
  card(s, 'findings-panel', 624, 155, 596, 467, C.paleTeal);
  text(s, 'findings-title', 'Nhận xét', 654, 180, 536, 42, 31, C.teal, true);
  paragraph(s, 'finding-dominance', 'Cụm 2 chiếm ưu thế', `${core.n}/${total - missing.n} tỉnh đủ điểm thuộc Cụm 2.`, 654, 241, 536, 90, 25);
  paragraph(s, 'finding-sparse', 'Các tỉnh cùng nhãn −1 có điểm khác nhau', `Trung vị 4.2 nhóm ${high.n}: ${dec(high.median_42)} · vùng dày: ${dec(core.median_42)}.\nTrung vị 6.1 nhóm ${low.n}: ${dec(low.median_61)} · vùng dày: ${dec(core.median_61)}.`, 654, 348, 536, 124, 23);
  paragraph(s, 'finding-within', 'Vùng dày vẫn có khác biệt về 6.1', `${d.core_lower_n} tỉnh có 6.1 dưới mốc nội bộ ${dec(d.threshold_61, 4)}.`, 654, 490, 536, 99, 24);
  notes(s, 'Thống kê mô tả 63 tỉnh năm 2024: 48 trong vùng dày (76,2%), 8 phía điểm cao (12,7%), 5 ở nhóm 6.1 thấp (7,9%), 2 thiếu dữ liệu (3,2%).', ['results/papi_observed_grid_2024.csv', 'results/stakeholder_province_summary_2024.csv', 'reports/Nhom15_BaoCao_STING_PAPI.docx']);
}
// 14. Public healthcare scores and counts below the reference threshold.
{
  const s = slide('Thống kê 4.2 và 6.1 theo nhóm tỉnh');
  const zones = d.health_by_zone;
  const eligible = zones.reduce((sum, group) => sum + group.n, 0);
  const below = zones.reduce((sum, group) => sum + group.below, 0);
  const [core] = zones;
  const threshold = dec(d.threshold_61, 4);
  text(s, 'Subtitle', `PAPI 2024 trên ${eligible}/${d.observed.length} tỉnh đủ điểm 4.2 và 6.1`, 60, 117, 1160, 34, 24, C.gray);
  table(s, 'health-score-summary', [
    ['Nhóm tỉnh', 'Số tỉnh', 'Trung vị 4.2', 'Trung vị 6.1', 'Q1–Q3 của 6.1'],
    ...zones.map(g => [g.label, g.n, dec(g.median_42), dec(g.median), `${dec(g.q25)}–${dec(g.q75)}`]),
  ], 60, 175, [355, 145, 220, 220, 220], [55, 62, 62], 24);
  text(s, 'health-below-title', `Tỉ lệ tỉnh có điểm 6.1 dưới mốc nội bộ ${threshold}`, 60, 393, 1160, 34, 28, C.navy, true);
  for (const [i, g] of zones.entries()) {
    const y = 447 + i * 61;
    const share = g.below / g.n;
    text(s, `health-group-${i}`, g.label, 60, y, 263, 34, 24, C.ink, true);
    card(s, `health-total-${i}`, 334, y + 4, 596, 24, C.light);
    card(s, `health-below-${i}`, 334, y + 4, 596 * share, 24, i === 0 ? C.teal : C.blue);
    text(s, `health-share-${i}`, `${g.below}/${g.n} tỉnh (${pct(share)})`, 957, y, 263, 34, 24, C.ink, true);
  }
  text(s, 'health-takeaway', `Ngoài vùng dày có trung vị 4.2 cao hơn và trung vị 6.1 thấp hơn.\nTrong ${below} tỉnh dưới mốc 6.1, ${core.below} tỉnh thuộc Cụm 2.`, 60, 590, 1160, 67, 26, C.teal, true);
  notes(s, `Chỉ tiêu 4.2 đo cảm nhận về kiểm soát tham nhũng trong cung ứng dịch vụ công, còn 6.1 là y tế công lập. Trung vị 4.2 ngoài vùng dày cao hơn ${dec(zones[1].median_42 - core.median_42, 8)} điểm. Trung vị 6.1 thấp hơn ${dec(core.median - zones[1].median, 8)} điểm. Q1–Q3 là khoảng giữa hai tứ phân vị của 6.1. Nhóm tính mốc nội bộ ${threshold} bằng Q1 trừ nửa IQR của 48 tỉnh Cụm 2. Tỷ lệ dưới mốc cao hơn ở ngoài vùng dày, còn số ca nhiều hơn trong Cụm 2. Vì hai điểm tham gia tạo nhóm, các chênh lệch là thống kê mô tả năm 2024. Đối chiếu hồ sơ y tế cùng kỳ ở cả hai nhóm là bước kiểm chứng tiếp theo.`, ['results/papi_observed_grid_2024.csv', 'results/stakeholder_province_summary_2024.csv', 'reports/Nhom15_BaoCao_STING_PAPI.docx']);
}
// 15. Complete 15-slide Synthesis: Conclusions, Methodological Limits & Next Steps.
{
  const s = slide('Kết luận, giới hạn và hướng phát triển');
  paragraph(s, 'contribution', '1. Kết luận cốt lõi từ toàn bộ nghiên cứu', '• STING 2D (3/4/5/2) minh bạch, truy vết từng ô (ARI = 0,950 giả lập; bất biến 869/869 z-score; 48 tỉnh Cụm 2, 12 tỉnh ở ô thưa, 1 ở ô rỗng và 2 thiếu dữ liệu năm 2024; Exp E giảm 79,6–82,8% số ô thăm).\n• Hồi quy 17 cấu hình làm rõ động lực AR(1)/Δ6.1 (CV R² 0,2732; W7 EN 0,0589), Conformal 90% phủ 56/59 tỉnh (94,9%), C3 nâng F1 CV 0,524 (Nested CV 0,480) và phần dư Ridge chưa phát hiện tự tương quan 5% (p = 0,7930).\n• Mở rộng đa chiều (QuantileSTING / CLIQUE) giảm nhiễu 8D còn 44,7% (Silh. +0,161); Year-FE CR1 giữ PCI ở 8D (p = 0,0156, Holm nhánh 0,0468; Holm 6 phép 0,0937; thăm dò 117/383 BH-FDR).', 60, 136, 1160, 190, 18.5);
  paragraph(s, 'limits', '2. Giới hạn phương pháp luận', '• Cụm 2 chiếm 96,8% điểm đã vào cụm STING. Với lưới 2D 16×16 và ngưỡng 5, tỷ lệ ngoài vùng dày là 49,0% khi chia phân vị và 19,6% khi chia đều.\n• Phân loại học nhãn do STING sinh. Đối chiếu PCI 8D còn mang tính thăm dò (TWFE p = 0,342 và Holm 6 phép p = 0,0937). Hồi kiểm chính dùng năm 2024.', 60, 338, 1160, 134, 19);
  paragraph(s, 'future', '3. Bước tiếp theo', '• Chuẩn bị lượt thẩm định 16 hồ sơ. Hai chuyên viên chấm độc lập khi đã ẩn nhãn STING.\n• Đối chiếu địa giới 63 và 34 tỉnh cùng thang đo trước khi kiểm chứng trên kỳ PAPI tiếp theo.', 60, 484, 1160, 120, 19);
  text(s, 'thanks', 'Cảm ơn thầy và các bạn. Nhóm xin nhận câu hỏi.', 60, 622, 1160, 36, 25, C.teal, true);
  notes(s, 'Slide 15 kết luận cô đọng 4 trụ cột của đồ án: STING 2D & bàn giao 63 tỉnh + benchmark top-down Exp E, hồi quy 17 cấu hình + Conformal 90% + W7 + C3/C1 kèm Nested CV/Platt, STING đa chiều QuantileSTING / CLIQUE, và suy luận bảng CR1/TWFE/Holm/FDR/Moran\'s I.', ['results/future_work.md', 'results/high_dim_sting.md', 'results/panel_inference.md', 'results/regression_deep_analysis.md', 'results/academic_rigor_summary.md', 'reports/Nhom15_BaoCao_STING_PAPI.docx'], ['https://www.vldb.org/conf/1997/P186.PDF', 'https://papi.org.vn/', 'https://doi.org/10.17632/wbk42j9wc8.1', 'https://otexts.com/fpp3/']);
}
if (ppt.slides.items.length !== d.slide_count) throw new Error('Slide count does not match evidence manifest');
await fs.mkdir(path.dirname(path.resolve(args.output)), { recursive: true });
await (await PresentationFile.exportPptx(ppt)).save(args.output);
if (args['render-dir']) {
  await fs.mkdir(args['render-dir'], { recursive: true });
  for (const [index, s] of ppt.slides.items.entries()) {
    const stem = `slide-${String(index + 1).padStart(2, '0')}`;
    const png = await ppt.export({ slide: s, format: 'png', scale: 1 });
    await fs.writeFile(path.join(args['render-dir'], `${stem}.png`), new Uint8Array(await png.arrayBuffer()));
    const layout = await s.export({ format: 'layout' });
    await fs.writeFile(path.join(args['render-dir'], `${stem}.layout.json`), await layout.text());
  }
}
console.log(`Saved ${ppt.slides.items.length} slides to ${args.output}`);
