-- ============================================================
-- 滴灌通联营协议模板占位符管理数据库
-- 生成日期: 2026-04-08
-- SQLite 建表脚本
-- ============================================================

PRAGMA encoding = 'UTF-8';
PRAGMA foreign_keys = ON;

-- ============================================================
-- 1. 法域表 (jurisdiction)
-- 存储法律适用地区，如"大陆法"、"香港法"
-- ============================================================
CREATE TABLE IF NOT EXISTS jurisdiction (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,  -- 主键
    code            TEXT    NOT NULL UNIQUE,             -- 法域编码，如 'mainland', 'hongkong'
    name            TEXT    NOT NULL,                    -- 法域中文名称，如 '大陆法', '香港法'
    description     TEXT                                 -- 备注说明
);

INSERT INTO jurisdiction (code, name, description) VALUES
('mainland',  '大陆法',  '适用中华人民共和国大陆法律'),
('hongkong',  '香港法',  '适用中华人民共和国香港特别行政区法律');


-- ============================================================
-- 2. 模板来源表 (template_source)
-- 存储模板文件信息，如 TS条款清单、JV联合经营协议
-- ============================================================
CREATE TABLE IF NOT EXISTS template_source (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,  -- 主键
    jurisdiction_id INTEGER NOT NULL,                    -- 所属法域
    code            TEXT    NOT NULL,                    -- 来源编码，如 'ts', 'jv'
    name            TEXT    NOT NULL,                    -- 来源中文名称，如 '条款清单（TS）'
    file_name       TEXT,                                -- 模板文件名
    description     TEXT,                                -- 备注说明
    UNIQUE(jurisdiction_id, code),
    FOREIGN KEY (jurisdiction_id) REFERENCES jurisdiction(id)
);

INSERT INTO template_source (jurisdiction_id, code, name, file_name, description) VALUES
(1, 'ts', '条款清单（TS）',       '条款清单（TS)示例-大陆-MCILC260311.docx',        '大陆法条款清单模板'),
(1, 'jv', '联合经营协议（JV）',   '联营协议-大陆-MCILC260311.docx',                  '大陆法联合经营协议模板'),
(2, 'ts', '条款清单（TS）',       '条款清单（TS）示例 - 香港法 - Legal260312.docx',   '香港法条款清单模板'),
(2, 'jv', '联合经营协议（JV）',   '联营协议（境外-香港法） - legal260312.docx',       '香港法联合经营协议模板');


-- ============================================================
-- 3. 占位符分组表 (placeholder_group)
-- 存储占位符的逻辑分组，如"主体信息-滴灌通"、"资金安排"等
-- ============================================================
CREATE TABLE IF NOT EXISTS placeholder_group (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,  -- 主键
    source_id       INTEGER NOT NULL,                    -- 所属模板来源
    code            TEXT    NOT NULL,                    -- 分组编码，如 'entity_dgt', 'fund'
    name            TEXT    NOT NULL,                    -- 分组中文名称
    sort_order      INTEGER NOT NULL DEFAULT 0,          -- 排序序号
    description     TEXT,                                -- 备注说明
    UNIQUE(source_id, code),
    FOREIGN KEY (source_id) REFERENCES template_source(id)
);


-- ============================================================
-- 4. 占位符表 (placeholder)
-- 存储每一个具体的占位符定义
-- ============================================================
CREATE TABLE IF NOT EXISTS placeholder (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,  -- 主键
    group_id        INTEGER NOT NULL,                    -- 所属分组
    placeholder_key TEXT    NOT NULL,                    -- 占位符原文key（与模板中 ${} 内的文字严格一致）
    type            TEXT    NOT NULL DEFAULT 'value',    -- 类型: value / choice / block / text
    is_required     INTEGER NOT NULL DEFAULT 1,          -- 是否必填: 1=必填, 0=可选
    sort_order      INTEGER NOT NULL DEFAULT 0,          -- 组内排序序号
    note            TEXT,                                -- 中文备注说明
    FOREIGN KEY (group_id) REFERENCES placeholder_group(id)
);


-- ============================================================
-- 5. 数据填充：大陆法 — 条款清单（TS） source_id = 1
-- ============================================================

-- 5.1 分组
INSERT INTO placeholder_group (source_id, code, name, sort_order) VALUES
(1, 'entity_info',       '主体信息',          10),
(1, 'fund',              '资金安排',          20),
(1, 'revenue_share',     '收入与分成',        30),
(1, 'share_period',      '分成期',            40),
(1, 'block_tranche',     '条件区块标记',      50),
(1, 'early_termination', '提前终止',          60),
(1, 'loss_closure',      '亏损闭店',          70),
(1, 'data_settlement',   '数据传输与分账',    80);

-- 5.2 占位符
-- group: 主体信息
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=1 AND code='entity_info'), '门店企业全称', 'value', 1, 10, '联营方全称'),
((SELECT id FROM placeholder_group WHERE source_id=1 AND code='entity_info'), '门店简称',     'value', 1, 20, NULL);

-- group: 资金安排
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=1 AND code='fund'), '联营资金金额',     'value', 1, 10, '人民币，TS中无"元"字'),
((SELECT id FROM placeholder_group WHERE source_id=1 AND code='fund'), '填写具体资金用途', 'value', 1, 20, NULL);

-- group: 收入与分成
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=1 AND code='revenue_share'), '固定分成比例', 'value', 1, 10, '百分比数字');

-- group: 分成期
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=1 AND code='share_period'), '滴灌通发出本次联营资金出资指令之日的当日',       'choice', 1, 10, '收入分成起始日选项一'),
((SELECT id FROM placeholder_group WHERE source_id=1 AND code='share_period'), '【】年【】月【】日',                               'choice', 1, 20, '收入分成起始日选项二 / 终止日（多次出现）'),
((SELECT id FROM placeholder_group WHERE source_id=1 AND code='share_period'), '滴灌通发出本次联营资金最后一期出资指令之日的当日', 'choice', 0, 30, '收入分成起始日选项三（多期出资时）'),
((SELECT id FROM placeholder_group WHERE source_id=1 AND code='share_period'), '年收益率比例',                                     'value',  1, 40, '百分比数字');

-- group: 条件区块标记
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=1 AND code='block_tranche'), '（一期出资适用）', 'block', 0, 10, '一期出资区块标记'),
((SELECT id FROM placeholder_group WHERE source_id=1 AND code='block_tranche'), '（多期出资适用）', 'block', 0, 20, '多期出资区块标记');

-- group: 提前终止（占位符与分成期、条件区块标记重复，无新增独立占位符，此处仅建空组备注）
-- 无需插入占位符行

-- group: 亏损闭店
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=1 AND code='loss_closure'), '时间周期', 'value', 1, 10, '连续亏损月数'),
((SELECT id FROM placeholder_group WHERE source_id=1 AND code='loss_closure'), '收入数额', 'value', 1, 20, '人民币收入阈值');

-- group: 数据传输与分账
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=1 AND code='data_settlement'), '系统自动传输',   'choice', 1, 10, '数据传输方式选项一'),
((SELECT id FROM placeholder_group WHERE source_id=1 AND code='data_settlement'), '手工上报',       'choice', 1, 20, '数据传输方式选项二'),
((SELECT id FROM placeholder_group WHERE source_id=1 AND code='data_settlement'), '每自然日/周/月', 'choice', 1, 30, '传输频率及分账频率；注意TS数据传输频率处模板原文为 ${每自然日/周/月 }（末尾含一个半角空格），分账频率处无空格，疑为模板排版问题，此处统一取无空格版本'),
((SELECT id FROM placeholder_group WHERE source_id=1 AND code='data_settlement'), '系统自动打款（即在自动分账系统对接完成后联营方和/或其他方通过自动分成的方式向滴灌通分配联营方收入分成）', 'choice', 1, 40, '分账方式选项一'),
((SELECT id FROM placeholder_group WHERE source_id=1 AND code='data_settlement'), '手动分账',       'choice', 1, 50, '分账方式选项二');


-- ============================================================
-- 6. 数据填充：大陆法 — 联合经营协议（JV） source_id = 2
-- ============================================================

-- 6.1 分组
INSERT INTO placeholder_group (source_id, code, name, sort_order) VALUES
(2, 'contract_no',           '合同编号',                                    10),
(2, 'entity_dgt',            '主体信息-滴灌通',                             20),
(2, 'entity_mgu',            '主体信息-联营方',                             30),
(2, 'entity_brand',          '主体信息-品牌方',                             40),
(2, 'entity_brand_agent',    '主体信息-品牌代理商',                         50),
(2, 'entity_parent',         '主体信息-总公司',                             60),
(2, 'entity_partner',        '主体信息-合作方',                             70),
(2, 'biz_model',             '合作模式',                                    80),
(2, 'fund',                  '资金安排',                                    90),
(2, 'multi_tranche',         '多期出资',                                   100),
(2, 'revenue_share',         '收入与分成',                                 110),
(2, 'share_period',          '分成期',                                     120),
(2, 'block_tranche',         '条件区块标记',                               130),
(2, 'loss_closure',          '亏损闭店',                                   140),
(2, 'data_transmission',     '数据传输',                                   150),
(2, 'block_data_report',     '数据传输区块标记',                           160),
(2, 'settlement',            '分账',                                       170),
(2, 'block_payment',         '分成付款区块标记',                           180),
(2, 'block_special_date',    '数据传输日与分成付款日特殊约定区块标记',     190),
(2, 'reconciliation',        '对账方案',                                   200),
(2, 'settlement_plan',       '分账方案',                                   210),
(2, 'account_mgu',           '账户信息-联营方',                            220),
(2, 'account_dgt',           '账户信息-滴灌通',                            230),
(2, 'invoice',               '发票',                                       240),
(2, 'breach',                '违约',                                       250),
(2, 'grace_period',          '宽限期',                                     260),
(2, 'signature',             '签署页',                                     270),
(2, 'annex2_rep_warranty',   '附件二-陈述保证',                            280),
(2, 'annex2_negative_info',  '附件二-告知负面信息',                        290),
(2, 'annex3_contact',        '附件三-联系方式与账号',                      300),
(2, 'annex4',                '附件四',                                     310);

-- 6.2 占位符

-- group: 合同编号
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='contract_no'), '联营协议编号', 'value', 1, 10, '合同编号');

-- group: 主体信息-滴灌通
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='entity_dgt'), '滴灌通签约主体名称',             'value', 1, 10, NULL),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='entity_dgt'), '滴灌通签约主体统一社会信用代码', 'value', 1, 20, NULL),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='entity_dgt'), '滴灌通签约主体注册地址',         'value', 1, 30, NULL),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='entity_dgt'), '滴灌通签约主体负责人',           'value', 1, 40, NULL);

-- group: 主体信息-联营方
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='entity_mgu'), 'MGU名称',                 'value', 1, 10, '联营方全称'),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='entity_mgu'), 'MGU统一社会信用代码',     'value', 1, 20, NULL),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='entity_mgu'), 'MGU注册地址',             'value', 1, 30, NULL),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='entity_mgu'), 'MGU负责人类型',           'value', 1, 40, '如"法定代表人"或"负责人"'),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='entity_mgu'), 'MGU负责人',               'value', 1, 50, NULL),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='entity_mgu'), 'MGU实际控制人姓名',       'value', 1, 60, '无空格版本'),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='entity_mgu'), 'MGU实际控制人身份证号码', 'value', 1, 70, NULL);

-- group: 主体信息-品牌方
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='entity_brand'), '品牌方名称',                 'value', 0, 10, '如有品牌方'),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='entity_brand'), '品牌方统一社会信用代码',     'value', 0, 20, NULL),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='entity_brand'), '品牌方注册地址',             'value', 0, 30, NULL),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='entity_brand'), '品牌方负责人类型',           'value', 0, 40, NULL),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='entity_brand'), '品牌方负责人',               'value', 0, 50, NULL),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='entity_brand'), '品牌方实际控制人姓名',       'value', 0, 60, NULL),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='entity_brand'), '品牌方实际控制人身份证号码', 'value', 0, 70, NULL);

-- group: 主体信息-品牌代理商
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='entity_brand_agent'), '品牌代理商名称',                 'value', 0, 10, '如有品牌代理商'),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='entity_brand_agent'), '品牌代理商统一社会信用代码',     'value', 0, 20, NULL),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='entity_brand_agent'), '品牌代理商注册地址',             'value', 0, 30, NULL),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='entity_brand_agent'), '品牌代理商负责人类型',           'value', 0, 40, NULL),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='entity_brand_agent'), '品牌方代理商负责人',             'value', 0, 50, '注意：模板原文为"品牌方代理商负责人"非"品牌代理商负责人"'),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='entity_brand_agent'), '品牌代理商实际控制人姓名',       'value', 0, 60, NULL),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='entity_brand_agent'), '品牌代理商实际控制人身份证号码', 'value', 0, 70, NULL);

-- group: 主体信息-总公司
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='entity_parent'), 'MGU总公司名称',         'value', 0, 10, NULL),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='entity_parent'), 'MGU总公司社会信用代码', 'value', 0, 20, NULL),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='entity_parent'), 'MGU总公司注册地址',     'value', 0, 30, NULL),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='entity_parent'), 'MGU总公司负责人',       'value', 0, 40, NULL);

-- group: 主体信息-合作方
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='entity_partner'), '合作方1姓名',             'value', 0, 10, NULL),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='entity_partner'), '合作方1身份证号码',       'value', 0, 20, NULL),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='entity_partner'), '合作方2名称',             'value', 0, 30, NULL),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='entity_partner'), '合作方2统一社会信用代码', 'value', 0, 40, NULL),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='entity_partner'), '合作方2注册地址',         'value', 0, 50, NULL),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='entity_partner'), '合作方2负责人类型',       'value', 0, 60, NULL),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='entity_partner'), '合作方2负责人',           'value', 0, 70, NULL);

-- group: 合作模式
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='biz_model'), '门店经营地址', 'value', 1, 10, NULL),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='biz_model'), '门店简称',     'value', 1, 20, NULL),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='biz_model'), '设备台数',     'value', 0, 30, '设备类协议时必填'),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='biz_model'), '设备类型',     'value', 0, 40, '设备类协议时必填');

-- group: 资金安排
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='fund'), '联营资金金额',     'value', 1, 10, 'JV中带"元"字'),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='fund'), '填写具体资金用途', 'value', 1, 20, NULL);

-- group: 多期出资
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='multi_tranche'), '出资期数',                           'value', 0, 10, '多期出资时必填'),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='multi_tranche'), '第1期出资金额',                      'value', 0, 20, NULL),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='multi_tranche'), '第2期出资金额',                      'value', 0, 30, NULL),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='multi_tranche'), '第3期出资金额',                      'value', 0, 40, NULL),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='multi_tranche'), '协议签署后最长天数',                 'value', 0, 50, '工作日数'),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='multi_tranche'), '正式开业最后日期',                   'value', 0, 60, NULL),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='multi_tranche'), '正式开业条件',                       'value', 0, 70, NULL),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='multi_tranche'), '联营方已完成装修并已正式开业运营；', 'text',  0, 80, '多期出资可选条件文本（注意末尾分号为中文全角）'),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='multi_tranche'), '自行补充其他出资条件；',             'text',  0, 90, '用户自定义条件（末尾中文全角分号）'),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='multi_tranche'), '自行补充其他出资条件',               'text',  0, 100, '用户自定义条件（无分号版本）');

-- group: 收入与分成
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='revenue_share'), '固定分成比例', 'value', 1, 10, '百分比数字'),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='revenue_share'), '年收益率比例', 'value', 1, 20, '百分比数字');

-- group: 分成期
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='share_period'), '滴灌通发出本次联营资金出资指令之日的当日',       'choice', 1, 10, '收入分成起始日选项一'),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='share_period'), '【】年【】月【】日',                               'choice', 1, 20, '收入分成起始日选项二 / 终止日'),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='share_period'), '滴灌通发出本次联营资金最后一期出资指令之日的当日', 'choice', 0, 30, '收入分成起始日选项三');

-- group: 条件区块标记
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='block_tranche'), '（一期出资适用）', 'block', 0, 10, NULL),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='block_tranche'), '（多期出资适用）', 'block', 0, 20, NULL);

-- group: 亏损闭店
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='loss_closure'), '时间周期', 'value', 1, 10, '连续亏损月数'),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='loss_closure'), '收入数额', 'value', 1, 20, '人民币');

-- group: 数据传输
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='data_transmission'), '系统自动传输',       'choice', 1, 10, '数据传输方式选项一'),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='data_transmission'), '手工上报',           'choice', 1, 20, '数据传输方式选项二'),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='data_transmission'), '每自然日/周/月',     'choice', 1, 30, '频率（传输+付款共用）'),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='data_transmission'), '13：00/8：00/18：00', 'choice', 1, 40, '传输截止时间（注意冒号为全角：）'),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='data_transmission'), '8/15/22',             'choice', 0, 50, '每月传输日期'),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='data_transmission'), '系统名 - 产品名（如有）- 版本号（如有）', 'value', 0, 60, '数据来源系统，系统自动传输时必填');

-- group: 数据传输区块标记
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='block_data_report'), '（每日上报）', 'block', 0, 10, NULL),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='block_data_report'), '（每周上报）', 'block', 0, 20, NULL),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='block_data_report'), '（每月上报）', 'block', 0, 30, NULL);

-- group: 分账
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='settlement'), '系统自动打款（即在自动分账系统对接完成后联营方和/或其他方通过自动分成的方式向滴灌通分配联营方收入分成）', 'choice', 1, 10, '分账方式选项一'),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='settlement'), '手动分账', 'choice', 1, 20, '分账方式选项二');

-- group: 分成付款区块标记
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='block_payment'), '（每日分成）', 'block', 0, 10, NULL),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='block_payment'), '（每周分成）', 'block', 0, 20, NULL),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='block_payment'), '（每月分成）', 'block', 0, 30, NULL);

-- group: 数据传输日与分成付款日特殊约定区块标记
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='block_special_date'), '（手动传数、手动分账适用）', 'block', 0, 10, NULL),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='block_special_date'), '（自动传数、自动分账适用）', 'block', 0, 20, NULL);

-- group: 对账方案
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='reconciliation'), '（手动付款）',                   'block', 0, 10, '对账方案区块标记'),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='reconciliation'), '（每日/每周一次系统自动扣款）', 'block', 0, 20, '对账方案区块标记'),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='reconciliation'), '（每月一次系统自动扣款）',       'block', 0, 30, '对账方案区块标记'),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='reconciliation'), '具体天数',                       'value', 1, 40, '补齐分配差额的自然日天数');

-- group: 分账方案
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='settlement_plan'), '具体分成方案名称', 'value',  0, 10, '系统自动分账时必填'),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='settlement_plan'), '是/否',           'choice', 0, 20, '分账账户是否为收入结算账户（线上账户类方案必填）');

-- group: 账户信息-联营方
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='account_mgu'), '联营方收款账户户名',   'value', 1, 10, NULL),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='account_mgu'), '联营方收款账户账号',   'value', 1, 20, NULL),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='account_mgu'), '联营方收款账户开户行', 'value', 1, 30, NULL),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='account_mgu'), '联营方收款账户开户支行', 'value', 1, 40, NULL);

-- group: 账户信息-滴灌通
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='account_dgt'), '分成款收款账户户名',   'value', 1, 10, NULL),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='account_dgt'), '分成款收款账户账号',   'value', 1, 20, NULL),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='account_dgt'), '分成款收款账户开户行', 'value', 1, 30, NULL),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='account_dgt'), '分成款收款账户开户支行', 'value', 1, 40, NULL);

-- group: 发票
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='invoice'), 'MGU纳税人识别号', 'value', 1, 10, NULL);

-- group: 违约
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='breach'), '违约金', 'value', 1, 10, '人民币金额（本次联营资金的20%）');

-- group: 宽限期
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='grace_period'), '具体时间点',                                             'value',  1, 10, '宽限期截止时间点（多次出现）'),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='grace_period'), '日/周（每周周一至周日）/月（每月第一日至最后一日）',     'choice', 1, 20, '宽限期对应周期');

-- group: 签署页
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='signature'), '滴灌通签约主体名称',       'value', 1, 10,  '签署页'),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='signature'), '联营方名称',               'value', 1, 20,  '签署页联营方盖章处'),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='signature'), '联营方实际控制人姓名',     'value', 1, 30,  '签署页实控人签字处（与MGU实际控制人姓名同值）'),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='signature'), '品牌方名称',               'value', 0, 40,  '签署页'),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='signature'), '品牌方实际控制人姓名',     'value', 0, 50,  '签署页'),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='signature'), '品牌代理商名称',           'value', 0, 60,  '签署页'),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='signature'), '品牌代理商实际控制人姓名', 'value', 0, 70,  '签署页'),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='signature'), 'MGU总公司名称',            'value', 0, 80,  '签署页'),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='signature'), '合作方1姓名',              'value', 0, 90,  '签署页'),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='signature'), '合作方2名称',              'value', 0, 100, '签署页');

-- group: 附件二-陈述保证
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='annex2_rep_warranty'), 'MGU 实际控制人姓名',       'value', 1, 10, '注意：模板原文"MGU"与"实际"之间有一个半角空格，与主体信息中的 MGU实际控制人姓名 不同'),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='annex2_rep_warranty'), '品牌方实际控制人姓名',     'value', 0, 20, '附件二第3条'),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='annex2_rep_warranty'), '品牌方名称',               'value', 0, 30, '附件二第3条'),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='annex2_rep_warranty'), '品牌代理商实际控制人姓名', 'value', 0, 40, '附件二第3条'),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='annex2_rep_warranty'), '品牌代理商名称',           'value', 0, 50, '附件二第3条');

-- group: 附件二-告知负面信息
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='annex2_negative_info'), 'MGU实际控制人姓名',         'value', 1, 10, '第4.10条告知负面信息中引用'),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='annex2_negative_info'), '品牌方实际控制人姓名',       'value', 0, 20, NULL),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='annex2_negative_info'), '品牌代理商实际控制人姓名',   'value', 0, 30, NULL);

-- group: 附件三-联系方式与账号
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='annex3_contact'), '【】个自然日',     'value', 1, 10, '提供账号信息的期限'),
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='annex3_contact'), '开通具体时间点',   'value', 1, 20, '为滴灌通开通子账号权限的时间');

-- group: 附件四
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=2 AND code='annex4'), '设备唯一识别码与地理位置列表', 'value', 0, 10, '设备类协议时必填');


-- ============================================================
-- 7. 数据填充：香港法 — 条款清单（TS） source_id = 3
-- ============================================================

-- 7.1 分组
INSERT INTO placeholder_group (source_id, code, name, sort_order) VALUES
(3, 'biz_model',        '合作模式',          10),
(3, 'fund',             '资金安排',          20),
(3, 'revenue_share',    '收入与分成',        30),
(3, 'share_period',     '分成期',            40),
(3, 'block_tranche',    '条件区块标记',      50),
(3, 'data_settlement',  '数据传输与分账',    60);

-- 7.2 占位符

-- group: 合作模式
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=3 AND code='biz_model'), '资产分布地域概况描述', 'value', 1, 10, NULL),
((SELECT id FROM placeholder_group WHERE source_id=3 AND code='biz_model'), '门店/项目数量',       'value', 1, 20, NULL),
((SELECT id FROM placeholder_group WHERE source_id=3 AND code='biz_model'), '门店/项目',           'value', 1, 30, '"门店"或"项目"');

-- group: 资金安排
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=3 AND code='fund'), '美元/港币',         'choice', 1, 10, '币种选择'),
((SELECT id FROM placeholder_group WHERE source_id=3 AND code='fund'), '联营资金金额',       'value',  1, 20, NULL),
((SELECT id FROM placeholder_group WHERE source_id=3 AND code='fund'), '填写具体资金用途',   'value',  1, 30, NULL);

-- group: 收入与分成
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=3 AND code='revenue_share'), '固定分成比例',   'value', 1, 10, '百分比数字'),
((SELECT id FROM placeholder_group WHERE source_id=3 AND code='revenue_share'), '收入来源描述',   'value', 1, 20, NULL),
((SELECT id FROM placeholder_group WHERE source_id=3 AND code='revenue_share'), '收入确认方式',   'value', 1, 30, NULL);

-- group: 分成期
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=3 AND code='share_period'), '滴灌通发出本次联营资金出资指令之日的当日',       'choice', 1, 10, '收入分成起始日选项一'),
((SELECT id FROM placeholder_group WHERE source_id=3 AND code='share_period'), '【】年【】月【】日',                               'choice', 1, 20, '收入分成起始日选项二 / 终止日（多次出现）'),
((SELECT id FROM placeholder_group WHERE source_id=3 AND code='share_period'), '滴灌通发出本次联营资金最后一期出资指令之日的当日', 'choice', 0, 30, '收入分成起始日选项三'),
((SELECT id FROM placeholder_group WHERE source_id=3 AND code='share_period'), '年收益率比例',                                     'value',  1, 40, '百分比数字');

-- group: 条件区块标记
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=3 AND code='block_tranche'), '（一期出资适用）', 'block', 0, 10, NULL),
((SELECT id FROM placeholder_group WHERE source_id=3 AND code='block_tranche'), '（多期出资适用）', 'block', 0, 20, NULL);

-- group: 数据传输与分账
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=3 AND code='data_settlement'), '系统自动传输',   'choice', 1, 10, '数据传输方式选项一'),
((SELECT id FROM placeholder_group WHERE source_id=3 AND code='data_settlement'), '手工上报',       'choice', 1, 20, '数据传输方式选项二'),
((SELECT id FROM placeholder_group WHERE source_id=3 AND code='data_settlement'), '每自然日/周/月', 'choice', 1, 30, '频率'),
((SELECT id FROM placeholder_group WHERE source_id=3 AND code='data_settlement'), '系统自动打款（即在自动分账系统对接完成后联营方和/或实际控制人通过自动分成的方式向滴灌通分配联营方收入分成）', 'choice', 1, 40, '注意：香港法TS中为"实际控制人"，大陆法TS中为"其他方"'),
((SELECT id FROM placeholder_group WHERE source_id=3 AND code='data_settlement'), '手动分账',       'choice', 1, 50, NULL);


-- ============================================================
-- 8. 数据填充：香港法 — 联合经营协议（JV） source_id = 4
-- ============================================================

-- 8.1 分组
INSERT INTO placeholder_group (source_id, code, name, sort_order) VALUES
(4, 'contract_no',           '合同编号',                                    10),
(4, 'entity_dgt',            '主体信息-滴灌通',                             20),
(4, 'entity_mgu',            '主体信息-联营方',                             30),
(4, 'entity_controller',     '主体信息-实际控制人',                         40),
(4, 'biz_model',             '合作模式',                                    50),
(4, 'fund',                  '资金安排',                                    60),
(4, 'multi_tranche',         '多期出资',                                    70),
(4, 'revenue_share',         '收入与分成',                                  80),
(4, 'share_period',          '分成期',                                      90),
(4, 'block_tranche',         '条件区块标记',                               100),
(4, 'data_transmission',     '数据传输',                                   110),
(4, 'block_data_report',     '数据传输区块标记',                           120),
(4, 'settlement',            '分账',                                       130),
(4, 'block_payment',         '分成付款区块标记',                           140),
(4, 'block_special_date',    '数据传输日与分成付款日特殊约定区块标记',     150),
(4, 'reconciliation',        '对账方案',                                   160),
(4, 'settlement_plan',       '分账方案',                                   170),
(4, 'account_mgu',           '账户信息-联营方',                            180),
(4, 'breach',                '违约',                                       190),
(4, 'grace_period',          '宽限期',                                     200),
(4, 'signature',             '签署页',                                     210),
(4, 'annex2_rep_warranty',   '附件二-陈述保证',                            220),
(4, 'annex3_contact',        '附件三-联系方式与账号',                      230);

-- 8.2 占位符

-- group: 合同编号
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='contract_no'), '联营协议编号', 'value', 1, 10, NULL);

-- group: 主体信息-滴灌通
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='entity_dgt'), '滴灌通签约主体名称',           'value', 1, 10, NULL),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='entity_dgt'), '滴灌通所处地区唯一识别码名称', 'value', 1, 20, '如"公司注册编号"'),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='entity_dgt'), '滴灌通所处地区唯一识别码号码', 'value', 1, 30, NULL),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='entity_dgt'), '滴灌通注册地址',               'value', 1, 40, NULL);

-- group: 主体信息-联营方
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='entity_mgu'), '联营方签约主体名称',           'value', 1, 10, NULL),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='entity_mgu'), '联营方所处地区唯一识别码名称', 'value', 1, 20, NULL),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='entity_mgu'), '联营方所处地区唯一识别码号码', 'value', 1, 30, NULL),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='entity_mgu'), '联营方注册地址',               'value', 1, 40, NULL);

-- group: 主体信息-实际控制人
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='entity_controller'), '联营方实际控制人一姓名',     'value', 1, 10, NULL),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='entity_controller'), '联营方实际控制人一证件类型', 'value', 1, 20, '如"护照号码"'),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='entity_controller'), '联营方实际控制人一证件号码', 'value', 1, 30, NULL),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='entity_controller'), '联营方实际控制人一地址',     'value', 1, 40, NULL),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='entity_controller'), '联营方实际控制人二姓名',     'value', 1, 50, NULL),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='entity_controller'), '联营方实际控制人二证件类型', 'value', 1, 60, NULL),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='entity_controller'), '联营方实际控制人二证件号码', 'value', 1, 70, NULL),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='entity_controller'), '联营方实际控制人二地址',     'value', 1, 80, NULL),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='entity_controller'), '联营方实际控制人姓名',       'value', 1, 90, '鉴于条款 + 附件二中使用');

-- group: 合作模式
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='biz_model'), '资产分布地域概况描述', 'value', 1, 10, NULL),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='biz_model'), '门店/项目数量',       'value', 1, 20, NULL),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='biz_model'), '门店/项目',           'value', 1, 30, NULL);

-- group: 资金安排
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='fund'), '美元/港币',         'choice', 1, 10, '币种'),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='fund'), '联营资金金额',       'value',  1, 20, NULL),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='fund'), '填写具体资金用途',   'value',  1, 30, NULL);

-- group: 多期出资
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='multi_tranche'), '出资期数',                           'value', 0, 10,  NULL),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='multi_tranche'), '第1期出资金额',                      'value', 0, 20,  NULL),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='multi_tranche'), '第2期出资金额',                      'value', 0, 30,  '注意：模板原文此处为"${美元/港币} ${第2期出资金额}元"，多出"元"字，与第一期及总金额处格式不一致，疑为模板笔误'),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='multi_tranche'), '第3期出资金额',                      'value', 0, 40,  '注意：模板原文此处为"${美元/港币} ${第3期出资金额}元"，多出"元"字，与第一期及总金额处格式不一致，疑为模板笔误'),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='multi_tranche'), '协议签署后最长天数',                 'value', 0, 50,  '工作日数'),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='multi_tranche'), '正式开业最后日期',                   'value', 0, 60,  NULL),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='multi_tranche'), '正式开业条件',                       'value', 0, 70,  NULL),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='multi_tranche'), '联营方已完成装修并已正式开业运营；', 'text',  0, 80,  '多期出资可选条件文本（末尾中文全角分号）'),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='multi_tranche'), '自行补充其他出资条件；',             'text',  0, 90,  '用户自定义条件（末尾中文全角分号）'),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='multi_tranche'), '自行补充其他出资条件',               'text',  0, 100, '用户自定义条件（无分号版本）');

-- group: 收入与分成
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='revenue_share'), '收入来源描述', 'value', 1, 10, NULL),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='revenue_share'), '固定分成比例', 'value', 1, 20, NULL);

-- group: 分成期
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='share_period'), '滴灌通发出本次联营资金出资指令之日的当日',       'choice', 1, 10, NULL),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='share_period'), '【】年【】月【】日',                               'choice', 1, 20, NULL),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='share_period'), '滴灌通发出本次联营资金最后一期出资指令之日的当日', 'choice', 0, 30, NULL),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='share_period'), '年收益率比例',                                     'value',  1, 40, NULL);

-- group: 条件区块标记
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='block_tranche'), '（一期出资适用）', 'block', 0, 10, NULL),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='block_tranche'), '（多期出资适用）', 'block', 0, 20, NULL);

-- group: 数据传输
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='data_transmission'), '系统自动传输',       'choice', 1, 10, NULL),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='data_transmission'), '手工上报',           'choice', 1, 20, NULL),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='data_transmission'), '每自然日/周/月',     'choice', 1, 30, NULL),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='data_transmission'), '13：00/8：00/18：00', 'choice', 1, 40, '注意全角冒号：'),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='data_transmission'), '8/15/22',             'choice', 0, 50, '每月传输日期'),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='data_transmission'), '系统名 - 产品名（如有） - 版本号（如有）', 'value', 0, 60, '注意：香港法模板中破折号两侧各有一个半角空格，与大陆法第二个破折号前有空格后无空格不同');

-- group: 数据传输区块标记
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='block_data_report'), '（每日上报）', 'block', 0, 10, NULL),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='block_data_report'), '（每周上报）', 'block', 0, 20, NULL),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='block_data_report'), '（每月上报）', 'block', 0, 30, NULL);

-- group: 分账
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='settlement'), '系统自动打款（即在自动分账系统对接完成后联营方和/或实际控制人通过自动分成的方式向滴灌通分配联营方收入分成）', 'choice', 1, 10, '注意：香港法JV中为"实际控制人"'),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='settlement'), '手动分账', 'choice', 1, 20, NULL);

-- group: 分成付款区块标记
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='block_payment'), '（每日分成）', 'block', 0, 10, NULL),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='block_payment'), '（每周分成）', 'block', 0, 20, NULL),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='block_payment'), '（每月分成）', 'block', 0, 30, NULL);

-- group: 数据传输日与分成付款日特殊约定区块标记
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='block_special_date'), '（手动传数、手动分账）',     'block', 0, 10, '注意：香港法为"（手动传数、手动分账）"，大陆法为"（手动传数、手动分账适用）"，文字不同'),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='block_special_date'), '（自动传数、自动分账适用）', 'block', 0, 20, '两套法域此处文字一致');

-- group: 对账方案
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='reconciliation'), '（手动付款）',                   'block', 0, 10, NULL),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='reconciliation'), '（每日/每周一次系统自动扣款）', 'block', 0, 20, NULL),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='reconciliation'), '（每月一次系统自动扣款）',       'block', 0, 30, NULL),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='reconciliation'), '具体天数',                       'value', 1, 40, '补齐分配差额天数');

-- group: 分账方案
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='settlement_plan'), '具体分成方案名称', 'value',  0, 10, '系统自动分账时必填'),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='settlement_plan'), '是/否',           'choice', 0, 20, '分账账户是否为收入结算账户');

-- group: 账户信息-联营方
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='account_mgu'), '联营方收款账户户名',   'value', 1, 10, NULL),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='account_mgu'), '联营方收款账户账号',   'value', 1, 20, NULL),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='account_mgu'), '联营方收款账户开户行', 'value', 1, 30, NULL),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='account_mgu'), '联营方收款账户SWIFT',  'value', 1, 40, NULL);

-- group: 违约
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='breach'), '违约金币种', 'value', 1, 10, NULL),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='breach'), '违约金数额', 'value', 1, 20, '本次联营资金的20%');

-- group: 宽限期
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='grace_period'), '具体时间点',                                             'value',  1, 10, '宽限期截止时间点'),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='grace_period'), '日/周（每周周一至周日）/月（每月第一日至最后一日）',     'choice', 1, 20, '宽限期对应周期');

-- group: 签署页
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='signature'), '滴灌通签约主体名称',     'value', 1, 10, NULL),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='signature'), '联营方名称',             'value', 1, 20, '签署页联营方处'),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='signature'), '联营方实际控制人一姓名', 'value', 1, 30, '签署页'),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='signature'), '联营方实际控制人二姓名', 'value', 1, 40, '签署页');

-- group: 附件二-陈述保证
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='annex2_rep_warranty'), '联营方实际控制人姓名', 'value', 1, 10, '附件二第二条第3项');

-- group: 附件三-联系方式与账号
INSERT INTO placeholder (group_id, placeholder_key, type, is_required, sort_order, note) VALUES
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='annex3_contact'), '项目负责人的名字', 'value', 1, 10, '滴灌通联系人'),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='annex3_contact'), '项目负责人的邮箱', 'value', 1, 20, '@microconnect.com 前缀'),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='annex3_contact'), '【】个自然日',     'value', 1, 30, '提供账号信息的期限'),
((SELECT id FROM placeholder_group WHERE source_id=4 AND code='annex3_contact'), '开通具体时间点',   'value', 1, 40, NULL);


-- ============================================================
-- 9. 辅助视图：按法域+来源+分组查看全部占位符
-- ============================================================
CREATE VIEW IF NOT EXISTS v_all_placeholders AS
SELECT
    j.name                  AS jurisdiction_name,   -- 法域
    ts.name                 AS source_name,         -- 模板来源
    ts.file_name            AS source_file,         -- 模板文件名
    pg.name                 AS group_name,          -- 分组名称
    pg.sort_order           AS group_sort,          -- 分组排序
    p.placeholder_key       AS placeholder_key,     -- 占位符原文key
    p.type                  AS placeholder_type,    -- 类型
    p.is_required           AS is_required,         -- 是否必填
    p.sort_order            AS item_sort,           -- 组内排序
    p.note                  AS note                 -- 备注
FROM placeholder p
JOIN placeholder_group pg ON p.group_id = pg.id
JOIN template_source ts   ON pg.source_id = ts.id
JOIN jurisdiction j       ON ts.jurisdiction_id = j.id
ORDER BY j.id, ts.id, pg.sort_order, p.sort_order;


-- ============================================================
-- 10. 辅助视图：跨法域占位符差异对比（同名key在不同法域中的差异）
-- ============================================================
CREATE VIEW IF NOT EXISTS v_cross_jurisdiction_diff AS
SELECT
    p1.placeholder_key,
    j1.name AS jurisdiction_1,
    ts1.code AS source_1,
    p1.type AS type_1,
    p1.is_required AS required_1,
    p1.note AS note_1,
    j2.name AS jurisdiction_2,
    ts2.code AS source_2,
    p2.type AS type_2,
    p2.is_required AS required_2,
    p2.note AS note_2
FROM placeholder p1
JOIN placeholder_group pg1 ON p1.group_id = pg1.id
JOIN template_source ts1   ON pg1.source_id = ts1.id
JOIN jurisdiction j1       ON ts1.jurisdiction_id = j1.id
JOIN placeholder p2        ON p1.placeholder_key = p2.placeholder_key AND p1.id < p2.id
JOIN placeholder_group pg2 ON p2.group_id = pg2.id
JOIN template_source ts2   ON pg2.source_id = ts2.id
JOIN jurisdiction j2       ON ts2.jurisdiction_id = j2.id
WHERE j1.id <> j2.id
ORDER BY p1.placeholder_key;

-- ============================================================
-- 补充表：合同实例 + 占位符填充值
-- 在原有 schema 基础上追加
-- ============================================================

-- 11. 合同实例表 (contract_instance)
-- 每一份即将生成的正式文件对应一条记录
CREATE TABLE IF NOT EXISTS contract_instance (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    jurisdiction_id INTEGER NOT NULL,                        -- 法域
    instance_name   TEXT    NOT NULL,                        -- 合同实例名称，如"XX品牌深圳南山店联营协议"
    status          TEXT    NOT NULL DEFAULT 'draft',        -- 状态: draft / filled / generated / signed
    created_at      TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at      TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    note            TEXT,
    FOREIGN KEY (jurisdiction_id) REFERENCES jurisdiction(id)
);

-- 12. 占位符填充值表 (placeholder_value)
-- 每份合同实例中，每个占位符对应一个实际填充值
CREATE TABLE IF NOT EXISTS placeholder_value (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    instance_id     INTEGER NOT NULL,                        -- 所属合同实例
    placeholder_id  INTEGER NOT NULL,                        -- 对应的占位符定义
    filled_value    TEXT,                                     -- 实际填充值
    filled_by       TEXT,                                     -- 填写人
    filled_at       TEXT DEFAULT (datetime('now', 'localtime')),
    note            TEXT,
    UNIQUE(instance_id, placeholder_id),
    FOREIGN KEY (instance_id)    REFERENCES contract_instance(id),
    FOREIGN KEY (placeholder_id) REFERENCES placeholder(id)
);

-- 13. 生成记录表 (generation_log)
-- 记录每次文件生成的历史
CREATE TABLE IF NOT EXISTS generation_log (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    instance_id     INTEGER NOT NULL,
    source_id       INTEGER NOT NULL,                        -- 使用的模板来源（TS/JV）
    template_file   TEXT    NOT NULL,                        -- 模板文件路径
    output_file     TEXT    NOT NULL,                        -- 输出文件路径
    generated_at    TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    status          TEXT    NOT NULL DEFAULT 'success',      -- success / error
    error_message   TEXT,
    FOREIGN KEY (instance_id) REFERENCES contract_instance(id),
    FOREIGN KEY (source_id)   REFERENCES template_source(id)
);

-- 14. 辅助视图：查看某合同实例的填充进度
CREATE VIEW IF NOT EXISTS v_instance_fill_progress AS
SELECT
    ci.id                   AS instance_id,
    ci.instance_name,
    j.name                  AS jurisdiction_name,
    ts.name                 AS source_name,
    pg.name                 AS group_name,
    p.placeholder_key,
    p.type                  AS placeholder_type,
    p.is_required,
    pv.filled_value,
    CASE
        WHEN p.is_required = 1 AND (pv.filled_value IS NULL OR pv.filled_value = '')
        THEN '未填写（必填）'
        WHEN p.is_required = 0 AND (pv.filled_value IS NULL OR pv.filled_value = '')
        THEN '未填写（可选）'
        ELSE '已填写'
    END AS fill_status
FROM contract_instance ci
JOIN jurisdiction j        ON ci.jurisdiction_id = j.id
CROSS JOIN placeholder p
JOIN placeholder_group pg  ON p.group_id = pg.id
JOIN template_source ts    ON pg.source_id = ts.id AND ts.jurisdiction_id = ci.jurisdiction_id
LEFT JOIN placeholder_value pv ON pv.instance_id = ci.id AND pv.placeholder_id = p.id
ORDER BY ci.id, ts.id, pg.sort_order, p.sort_order;

-- 15. 辅助视图：检查必填项是否全部填完
CREATE VIEW IF NOT EXISTS v_instance_missing_required AS
SELECT
    ci.id                   AS instance_id,
    ci.instance_name,
    ts.name                 AS source_name,
    pg.name                 AS group_name,
    p.placeholder_key,
    p.note
FROM contract_instance ci
JOIN jurisdiction j        ON ci.jurisdiction_id = j.id
CROSS JOIN placeholder p
JOIN placeholder_group pg  ON p.group_id = pg.id
JOIN template_source ts    ON pg.source_id = ts.id AND ts.jurisdiction_id = ci.jurisdiction_id
LEFT JOIN placeholder_value pv ON pv.instance_id = ci.id AND pv.placeholder_id = p.id
WHERE p.is_required = 1
  AND (pv.filled_value IS NULL OR pv.filled_value = '')
ORDER BY ci.id, ts.id, pg.sort_order, p.sort_order;

