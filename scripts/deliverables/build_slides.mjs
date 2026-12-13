/**
 * Editable 12-slide STING–PAPI defense presentation, authored with @oai/artifact-tool.
 * Matches the upgraded 12-slide visual specification implemented in slides_author.py.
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
  text(s, 'goals', 'Thuật toán gốc: Wei Wang, Jiong Yang & Richard R. Muntz (VLDB 1997) · https://www.vldb.org/conf/1997/P186.PDF\n63 tỉnh, thành phố · Dịch chuyển giữa các cụm · Độ nhạy của lưới STING', 72, 415, 1120, 85, 22, C.white);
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
  text(s, 'toy-result', 'DFS đi từ (0, 2) → (1, 2) và (2, 0) → (2, 1).\nHai cụm 7 điểm và một điểm lẻ (−1).', 775, 382, 445, 58, 17.5);
  text(s, 'implementation', 'PAPI 2D · Lưới 16 × 16 (L=3, f=4), min_count = 5.\nÁnh xạ từng trục xⱼ về [0, R−1], giữ bất biến\nz-score 869/869 ô và tắt mặc định significance_z.', 775, 456, 445, 142, 17.5, C.navy, true);
  text(s, 'synthetic', `Giả lập 240 điểm: ARI = ${dec(d.synthetic_ari)} · ${d.synthetic_clusters} cụm tách biệt · ${d.synthetic_noise}/240 điểm nhãn −1.`, 55, 620, 1165, 36, 19.5, C.teal, true);
  const { train_n, validation_n, rows: [three, five, eight] } = d.min_count_comparison;
  notes(s, `Wang, Yang và Muntz [1, pp. 190–191] chọn ô theo truy vấn và dùng BFS theo mật độ lân cận. Nhóm nối các ô từ 5 điểm có chung cạnh bằng DFS. Cùng đồ thị thì BFS và DFS tìm cùng thành phần. Nhóm cài đặt thêm kẹp biên, ổn định phép tính xác suất và tách bước dựng lưới, nối ô dày và gán điểm mới. Với P₁ = 10⁻¹⁸ và n = 10¹⁸, phép tính trực tiếp float64 cho 0. Dùng log1p và expm1 cho 0,6321205588285577. Ở minh họa 3 × 3, hai vùng đều có bảy điểm và chỉ chạm góc. Khi ngăn xếp rỗng, DFS bắt đầu cụm mới từ ô dày chưa thăm.\nChọn cấu hình trên ${train_n} quan sát học và ${validation_n} quan sát kiểm tra. Ngưỡng 5 phủ ${five.covered_validation}/${validation_n} và dẫn đầu lượt dò đã công bố với ${dec(five.score, 4)}. Ngưỡng 8 phủ ${eight.covered_validation}/${validation_n} và trượt bộ lọc. Ngưỡng 3 là phép tính bổ sung, phủ ${three.covered_validation}/${validation_n} và đạt ${dec(three.score, 4)}. Cụm lớn nhất ở ngưỡng 3 có ${three.largest_cluster} điểm, so với ${five.largest_cluster} ở ngưỡng 5.`, ['src/sting.py', 'src/high_dim.py', 'scripts/common/midterm_clustering.py', 'notebooks/Nhom15_STING_PAPI.ipynb', 'scripts/analysis/predict_sweep.py', 'results/predict_config_search.csv'], ['https://www.vldb.org/conf/1997/P186.PDF', 'https://doi.org/10.1145/276304.276314']);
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
  const s = slide('So sánh STING với bốn cách phân cụm khác');
  const methods = d.comparison_five;
  text(s, 'shared', `808 điểm lịch sử   ·   Silhouette [7] trên ${d.shared_n} điểm chung   ·   Giữ nhãn qua 200 lần lấy mẫu lại theo tỉnh`, 55, 109, 1170, 41, 21, C.navy);
  table(s, 'comparison', [['Phương pháp', 'Số cụm', 'Nhãn −1', `Silhouette / ${d.shared_n}`, 'Giữ nhãn'],
    ...methods.map(r => [r.method, String(r.clusters), pct(r.noise), dec(r.silhouette), r.retention === null ? 'Chưa đo' : dec(r.retention)])],
    55, 169, [361, 152, 178, 262, 217], [54, 56, 56, 56, 56, 56], 24);
  const pc = d.post_clustering;
  const ms = v => Number(v).toFixed(1).replace('.', ',');
  const dot = v => String(v).replace(/\B(?=(\d{3})+(?!\d))/g, '.');
  const list = values => (values.length === 1 ? values[0] : values.slice(0, -1).join(', ') + ' và ' + values[values.length - 1]);
  const fastestBy = algo => Object.entries(pc.fastest).filter(([, a]) => a === algo).map(([n]) => dot(n));
  text(s, 'reading', `K-Means đạt Silhouette cao nhất (${dec(methods[1].silhouette)}). STING xác định ${pc.sting_noise}/808 điểm ngoài vùng dày.`, 55, 530, 1170, 78, 27, C.teal, true);
  text(s, 'affine', `Kiểm tra chuẩn hóa   ·   ${d.same_cells}/869 điểm giữ nguyên ô STING sau chuẩn hóa z-score.`, 55, 631, 1170, 48, 22, C.navy);
  const details = methods.map(r => `${r.method} ${dec(r.db)} / ${dec(r.ch, 1)}`).join(' | ');
  const stability = methods.filter(r => r.ari !== null).map(r => `${r.method} ${dec(r.ari)}`).join(' | ');
  notes(s, `Đánh giá sau phân cụm trên tập riêng. Silhouette của STING ${dec(pc.silhouette['STING (đóng băng)'])}, K-Means ${dec(pc.silhouette['K-Means k=2'])}, DBSCAN ${dec(pc.silhouette['DBSCAN eps=0.2'])}. DBSCAN so với STING có ARI ${dec(pc.ari['DBSCAN eps=0.2'])} và NMI ${dec(pc.nmi['DBSCAN eps=0.2'])}. DB [9] / CH [10] · ${details}. ARI khi lấy mẫu lại · ${stability}. Ablation · Hạ ngưỡng từ 5 xuống 3 cho ${pc.lower_threshold_in}/${pc.holdout_n} tỉnh vào cụm. Hiệu năng · DBSCAN nhanh nhất ở ${list(fastestBy('DBSCAN'))} điểm (${ms(pc.total_ms['808'].DBSCAN)} ms tại 808 điểm). STING nhanh nhất ở ${list(fastestBy('STING'))} điểm trong các lượt đo.`, ['src/sting.py', 'results/rigor_unsupervised_baselines.csv', 'results/cluster_evaluation_metrics.csv', 'results/sting_ablation.csv', 'results/sting_efficiency.csv']);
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
  const t = table(s, 'groups', [['Nhóm mô tả', 'Tỉnh (%)', 'Trung vị\n4.2', 'Trung vị\n6.1'], ...d.groups.map(g => [names[g.key], g.n + ' (' + pct(g.n/63) + ')', g.median_42 === null ? '—' : dec(g.median_42), g.median_61 === null ? '—' : dec(g.median_61)])], 640, 206, [242, 140, 99, 99], [60, 67, 83, 83, 64], 19);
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
// 08. Within-province changes on the fixed grid.
{
  const s = slide('Rời Cụm 2 có đồng nghĩa với giảm điểm?');
  text(s, 'sample', '59 tỉnh đủ điểm cả hai năm 2023 và 2024', 60, 128, 1150, 50, 28, C.teal, true);
  table(s, 'changes', [['2023 → 2024','Số tỉnh','Trung vị Δ4.2','Trung vị Δ6.1','Cả hai tăng','Cả hai giảm'], ...d.province_stats.moves],
    60, 200, [266,120,204,204,180,186], [60,55,55,55,55], 21);
  text(s,'delta','Δ là điểm năm 2024 trừ điểm năm 2023 của cùng tỉnh.',60,490,1150,55,24);
  text(s,'finding','4/7 tỉnh rời Cụm 2 tăng cả hai điểm PAPI.',60,560,1150,82,38,C.teal,true);
  notes(s, 'Một tỉnh vào Cụm 2 dù cả hai điểm giảm. Dự báo chỉ nhận diện 0/11 tỉnh ngoài vùng dày. Phân biệt kết quả dự báo với nhãn từ điểm đã quan sát.', ['results/predict_all_years.csv']);
}
// 09. Diagonal joins and partial-cell counts.
{
  const s = slide('Nối thêm góc và đếm phần ô cắt biên');
  const w = d.walkthrough;
  text(s,'sample','808 điểm PAPI 2011–2023   ·   Lưới 16 × 16   ·   Ngưỡng 5 điểm',60,120,1150,50,25,C.teal,true);
  text(s,'joins','Hai góc nối ba cụm thành một',60,195,555,50,28,C.navy,true);
  table(s,'links',[['Cụm','Cặp ô chạm góc'],['0 và 2',w.links[0]],['1 và 2',w.links[1]]],60,255,[165,370],[60,70,70],23);
  text(s,'same','Nối cạnh cho 3 cụm. Nối thêm góc cho 1 cụm. Cả hai cách giữ 56 ô dày và 650 điểm.',60,475,535,125,24,C.teal,true);
  text(s,'queries','Sai số trên 200 vùng truy vấn',650,195,575,50,28,C.navy,true);
  table(s,'errors',[['Cách đếm','MAE (điểm)','Đếm thừa'],['Chỉ lấy ô nằm trọn',dec(w.mae_whole),'0/200'],['Ước lượng thêm ô biên',dec(w.mae_est),w.over+'/'+w.n]],650,255,[270,153,147],[60,70,70],20);
  text(s,'example','Hộp ở tâm có '+w.exact+' điểm. Chỉ đếm ô trọn cho '+w.whole+', ước lượng cho '+dec(w.estimate)+'.',650,475,570,125,24,C.teal,true);
  text(s,'subspace','Ngoài vùng dày có 19,6% với lưới đều và 49,0% với QuantileSTING. CLIQUE [4] tìm cụm trên tập con các chỉ tiêu.',60,610,1160,88,21);
  notes(s,'MAE là sai số tuyệt đối trung bình so với quét từng điểm. Dùng 200 hộp có điểm, hạt giống 42 và confidence = 1. Ước lượng có sai số lớn hơn ở '+w.worse+' hộp. Kiểm tra các điểm chưa phân định ở biên khớp quét toàn bộ trên '+w.refined_matches+'/'+w.n+' hộp, trung bình đọc lại '+dec(w.mean_checked,2)+' điểm.', ['scripts/analysis/sting_walkthrough.py','results/high_dim_sting.csv']);
}
// 10. Shift the grid and remove each province’s history separately.
{
  const s = slide('Tỉnh nào đổi trạng thái khi dịch lưới?');
  const a = d.province_stats;
  text(s,'count','Số lần vào vùng dày trong 16 vị trí lưới',55,120,620,50,24,C.navy,true);
  a.border.forEach(([name,n,inside], i) => {
    const y = 180 + 37*i;
    text(s,'province-'+i,name,55,y,180,34,19);
    card(s,'bar-'+i,240,y+6,n*23,18,inside ? C.teal : C.orange);
    text(s,'n-'+i,String(n),250+n*23,y,55,34,19);
  });
  text(s,'legend','Xanh là trong vùng dày, cam là ngoài vùng dày ở lưới gốc.',55,641,605,55,18);
  table(s,'stability',[['61 tỉnh đủ điểm','Số tỉnh'],['Luôn trong vùng dày',a.always_in],['Luôn ngoài vùng dày',a.always_out],['Đổi trạng thái',a.border.length]],665,135,[400,150],[65,60,60,60],23);
  paragraph(s,'omit','Bỏ lịch sử của từng tỉnh',a.kept+'/61 tỉnh giữ trạng thái. Chỉ Đồng Nai chuyển ra ngoài khi dựng lại lưới. Đồng Nai vào vùng dày ở '+a.dong_nai+'/16 vị trí.',670,440,535,240,24);
  notes(s,'Hai phép thử đo hai nguồn biến động khác nhau. Đối chiếu PCI cho Cụm 2 so với −1 có p = 0,7007. Wald bốn nhóm có F = 0,1586, p = 0,9237.', ['results/sting_stability_2024.csv']);
}
// 11. Public healthcare scores and counts below the reference threshold.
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
  const trials = d.health_sensitivity.map(r => `k = ${dec(r.k, 2)} → T = ${dec(r.cutoff, 4)} · ${r.inside}/${r.n_inside} và ${r.outside}/${r.n_outside}`).join(' | ');
  notes(s, `Đếm dưới mốc 6.1 trong cụm rồi ngoài vùng dày · ${trials}. Giữ nhãn STING cố định. Xem C28 và mục 5.3. Chỉ tiêu 4.2 đo cảm nhận về kiểm soát tham nhũng trong cung ứng dịch vụ công, còn 6.1 là y tế công lập. Trung vị 4.2 ngoài vùng dày cao hơn ${dec(zones[1].median_42 - core.median_42, 8)} điểm. Trung vị 6.1 thấp hơn ${dec(core.median - zones[1].median, 8)} điểm. Q1–Q3 là khoảng giữa hai tứ phân vị của 6.1. Nhóm tính mốc nội bộ ${threshold} bằng Q1 trừ nửa IQR của 48 tỉnh Cụm 2. Tỷ lệ dưới mốc cao hơn ở ngoài vùng dày, còn số ca nhiều hơn trong Cụm 2. Vì hai điểm tham gia tạo nhóm, các chênh lệch là thống kê mô tả năm 2024. Đối chiếu hồ sơ y tế cùng kỳ ở cả hai nhóm là bước kiểm chứng tiếp theo.`, ['results/papi_observed_grid_2024.csv', 'results/stakeholder_province_summary_2024.csv', 'reports/Nhom15_BaoCao_STING_PAPI.docx']);
}
// 12. Conclusions.
{
  const s = slide('Kết luận từ lưới STING trên dữ liệu PAPI');
  paragraph(s,'core','48/61 tỉnh đủ điểm thuộc Cụm 2','13 tỉnh ngoài vùng dày gồm 12 tỉnh ở ô thưa và một tỉnh ở ô rỗng.',60,135,1150,125);
  paragraph(s,'move','4/7 tỉnh rời Cụm 2 tăng cả hai chỉ tiêu','Đọc thay đổi điểm của cùng tỉnh qua hai năm trước khi diễn giải nhãn.',60,300,1150,125);
  paragraph(s,'stable','49/61 tỉnh giữ trạng thái qua 16 vị trí lưới','Với 12 tỉnh còn lại, cần đối chiếu số điểm trong ô và vị trí vạch chia.',60,465,1150,125);
  text(s,'thanks','Cảm ơn thầy và các bạn. Nhóm xin nhận câu hỏi.',60,630,1150,65,28,C.teal,true);
  notes(s,'Nhãn STING mô tả mật độ quan sát. Hai tỉnh thiếu điểm được thống kê riêng.', ['results/sting_stability_2024.csv']);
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
