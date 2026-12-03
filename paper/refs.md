# 参考文献（GB/T 7714-2015）

> 论文：《降雨如何重塑城市通勤的时间格局？——纽约地铁的多源时空可视分析与智能体辅助》
> 检索与核验：2026-12-03。所有条目的题名、作者、年份、卷（期）、页码、DOI 均逐条比对 Crossref / OpenAlex / Semantic Scholar 的 DOI 登记记录；中文两条比对《测绘学报》官网引文格式。**28 条全部核实，无待核条目**。
> 共 28 条：英文 26 条 + 中文 2 条；四组分别为 7 / 7 / 6 / 6 条。

---

## 一、降雨/天气与公共交通客流的弹性（7 条）

**[1]** BÖCKER L, DIJST M, PRILLWITZ J. Impact of everyday weather on individual daily travel behaviours in perspective: A literature review[J]. Transport Reviews, 2013, 33(1): 71-91. DOI: 10.1080/01441647.2012.747114.

- EN: Impact of Everyday Weather on Individual Daily Travel Behaviours in Perspective: A Literature Review
- 支撑：天气效应是「方式依赖、目的依赖」的，不能用单一的全网平均弹性概括；本文按工作日/周末、通勤/休闲拆分口径有文献依据。

**[2]** COOLS M, MOONS E, CREEMERS L, et al. Changes in travel behavior in response to weather conditions: Do type of weather and trip purpose matter?[J]. Transportation Research Record, 2010, 2157(1): 22-28. DOI: 10.3141/2157-03.

- EN: Changes in Travel Behavior in Response to Weather Conditions: Do Type of Weather and Trip Purpose Matter?
- 支撑：降雨首先改变的是方式选择与出行目的（开车/公交替代、休闲出行取消），客流总量只是替代与取消的净结果。

**[3]** GUO Z, WILSON N H M, RAHBEE A. Impact of weather on transit ridership in Chicago, Illinois[J]. Transportation Research Record, 2007, 2034(1): 3-10. DOI: 10.3141/2034-01.

- EN: Impact of Weather on Transit Ridership in Chicago, Illinois
- 支撑：天气—客流关系在日尺度与小时尺度上并不一致，早高峰对降雪/降雨更敏感，为「分时口径」提供了最早的实证动机。

**[4]** SINGHAL A, KAMGA C, YAZICI A. Impact of weather on urban transit ridership[J]. Transportation Research Part A: Policy and Practice, 2014, 69: 379-391. DOI: 10.1016/j.tra.2014.09.008.

- EN: Impact of Weather on Urban Transit Ridership
- 支撑：只有小时级模型才能分离「通勤时段 × 天气」的交互；日均模型会把早晚高峰方向相反的效应相互抵消。

**[5]** ZHOU M, WANG D, LI Q, et al. Impacts of weather on public transport ridership: Results from mining data from different sources[J]. Transportation Research Part C: Emerging Technologies, 2017, 75: 17-29. DOI: 10.1016/j.trc.2016.12.001.

- EN: Impacts of Weather on Public Transport Ridership: Results from Mining Data from Different Sources
- 支撑：多源数据可以把弹性拆到时段与站点，但弹性估计对样本筛选与聚合方式高度敏感——正是本文「口径审计」的问题起点。

**[6]** ZHU Y, OZBAY K, XIE K, et al. Using big data to study resilience of taxi and subway trips for Hurricanes Sandy and Irene[J]. Transportation Research Record, 2016, 2599(1): 70-80. DOI: 10.3141/2599-09.

- EN: Using Big Data to Study Resilience of Taxi and Subway Trips for Hurricanes Sandy and Irene
- 支撑：纽约地铁在极端天气下的恢复力存在显著的分站、分时差异，需要「站点 × 小时」粒度而非全网单值。

**[7]** GUO Y, HE B Y, CHOW J Y J, et al. Assessing subway ridership resilience under extreme weather with vine copula modeling[J]. npj Sustainable Mobility and Transport, 2026, 3(1): 25. DOI: 10.1038/s44333-026-00094-4.

- EN: Assessing Subway Ridership Resilience under Extreme Weather with Vine Copula Modeling
- 支撑：纽约地铁最新的分时证据显示强降水在高峰时段冲击最大、且站点间异质；但研究终点仍是弹性/分布变化，未追问「样本由哪些日子构成」。

### 本组 gap

既有研究已把「天气—客流」从日/月均值推进到小时级，并确认效应随时段、站点与天气类型而异；但分时结论几乎都建立在「雨时 vs 晴时」的直接对比上，**没有处理两类小时在星期、假日构成上的系统差异**。纽约相关文献又集中在飓风、暴雪等极端事件与恢复力，缺少对「日常降雨」的构成效应分解。本文要补的正是这一步：把口径本身当作可检验的对象，而不是默认的预处理。

---

## 二、时空交通数据的可视分析（7 条）

**[8]** ANDRIENKO G, ANDRIENKO N. Spatial generalization and aggregation of massive movement data[J]. IEEE Transactions on Visualization and Computer Graphics, 2011, 17(2): 205-219. DOI: 10.1109/TVCG.2010.44.

- EN: Spatial Generalization and Aggregation of Massive Movement Data
- 支撑：大规模移动数据必须先做空间概化与聚合，否则流线互相遮挡；本文「先聚合到 424 个复合站再编码」的做法属于这一传统。

**[9]** FERREIRA N, POCO J, VO H T, et al. Visual exploration of big spatio-temporal urban data: A study of New York City taxi trips[J]. IEEE Transactions on Visualization and Computer Graphics, 2013, 19(12): 2149-2158. DOI: 10.1109/TVCG.2013.226.

- EN: Visual Exploration of Big Spatio-Temporal Urban Data: A Study of New York City Taxi Trips
- 支撑：以纽约为对象的「查询—过滤—多视图联动」范式，是本文七视图共享选中态与时间轴的直接参照。

**[10]** GUO D. Flow mapping and multivariate visualization of large spatial interaction data[J]. IEEE Transactions on Visualization and Computer Graphics, 2009, 15(6): 1041-1048. DOI: 10.1109/TVCG.2009.143.

- EN: Flow Mapping and Multivariate Visualization of Large Spatial Interaction Data
- 支撑：OD 流需要专门的流映射与多变量编码，普通点符号或连线地图在数据量大时不可读。

**[11]** WOOD J, DYKES J, SLINGSBY A. Visualisation of origins, destinations and flows with OD maps[J]. The Cartographic Journal, 2010, 47(2): 117-129. DOI: 10.1179/000870410X12658023467367.

- EN: Visualisation of Origins, Destinations and Flows with OD Maps
- 支撑：把 OD 矩阵与地理小图并置，可同时读出流量大小与空间结构，是「矩阵 + 地图」组合编码的方法来源。

**[12]** ANDRIENKO G, ANDRIENKO N, DEMSAR U, et al. Space, time and visual analytics[J]. International Journal of Geographical Information Science, 2010, 24(10): 1577-1600. DOI: 10.1080/13658816.2010.508043.

- EN: Space, Time and Visual Analytics
- 支撑：时空可视分析的核心是「计算 + 交互 + 假设生成」，而非一次性出图；本文把口径切换做成可交互图层，符合这一范式。

**[13]** BACH B, DRAGICEVIC P, ARCHAMBAULT D, et al. A descriptive framework for temporal data visualizations based on generalized space-time cubes[J]. Computer Graphics Forum, 2017, 36(6): 36-61. DOI: 10.1111/cgf.12804.

- EN: A Descriptive Framework for Temporal Data Visualizations Based on Generalized Space-Time Cubes
- 支撑：时空立方体提供了组织时间维编码的描述框架，可用来论证本文为何选「站 × 时热力矩阵」而非 3D 动画。

**[14]** CHEN W, HUANG Z, WU F, et al. VAUD: A visual analysis approach for exploring spatio-temporal urban data[J]. IEEE Transactions on Visualization and Computer Graphics, 2018, 24(9): 2636-2648. DOI: 10.1109/TVCG.2017.2758362.

- EN: VAUD: A Visual Analysis Approach for Exploring Spatio-Temporal Urban Data
- 支撑：多视图协同 + 渐进式查询可支撑城市数据的探索式归因，说明「联动」不是装饰而是分析机制。

### 本组 gap

OD 流、时空立方体与多视图联动的方法已相当成熟，但多数系统把「时间」当作筛选器或动画维度，而不是**被比较的对象**；它们也很少允许用户并置同一份数据的两套定义，并观察结论如何随之翻转。面向城市移动的可视分析系统往往依赖后端或地图瓦片，难以作为可复现的论文附件分发。本文的六视图系统把「两套口径的落差」直接编码成一张可交互的方法图，正是对这一缺口的回应。

---

## 三、GTFS 驱动的可达性与等时圈（6 条）

**[15]** O'SULLIVAN D, MORRISON A, SHEARER J. Using desktop GIS for the investigation of accessibility by public transport: An isochrone approach[J]. International Journal of Geographical Information Science, 2000, 14(1): 85-104. DOI: 10.1080/136588100240976.

- EN: Using Desktop GIS for the Investigation of Accessibility by Public Transport: An Isochrone Approach
- 支撑：等时圈是公共交通可达性的经典表达，但其形状高度依赖网络与换乘假设，必须显式声明口径。

**[16]** TRIBBY C P, ZANDBERGEN P A. High-resolution spatio-temporal modeling of public transit accessibility[J]. Applied Geography, 2012, 34: 345-355. DOI: 10.1016/j.apgeog.2011.12.008.

- EN: High-Resolution Spatio-Temporal Modeling of Public Transit Accessibility
- 支撑：用 GTFS 时刻表可把可达性细化到小时级，暴露「全日平均」看不到的时段差异。

**[17]** SALONEN M, TOIVONEN T. Modelling travel time in urban networks: Comparable measures for private car and public transport[J]. Journal of Transport Geography, 2013, 31: 143-153. DOI: 10.1016/j.jtrangeo.2013.06.011.

- EN: Modelling Travel Time in Urban Networks: Comparable Measures for Private Car and Public Transport
- 支撑：公交与小汽车出行时间必须放在同一口径下比较，否则「可达性差」可能只是度量方式不同造成的。

**[18]** FARBER S, MORANG M Z, WIDENER M J. Temporal variability in transit-based accessibility to supermarkets[J]. Applied Geography, 2014, 53: 149-159. DOI: 10.1016/j.apgeog.2014.06.012.

- EN: Temporal Variability in Transit-Based Accessibility to Supermarkets
- 支撑：可达性在一天内显著波动，静态指标会系统性误判「服务不足」的时段与地区。

**[19]** FRANSEN K, NEUTENS T, FARBER S, et al. Identifying public transport gaps using time-dependent accessibility levels[J]. Journal of Transport Geography, 2015, 48: 176-187. DOI: 10.1016/j.jtrangeo.2015.09.008.

- EN: Identifying Public Transport Gaps Using Time-Dependent Accessibility Levels
- 支撑：用时变可达性识别服务缺口比单一峰值口径更稳健，为本文「30 分钟可达站」高亮提供方法合法性。

**[20]** OWEN A, LEVINSON D M. Modeling the commute mode share of transit using continuous accessibility to jobs[J]. Transportation Research Part A: Policy and Practice, 2015, 74: 110-122. DOI: 10.1016/j.tra.2015.02.002.

- EN: Modeling the Commute Mode Share of Transit Using Continuous Accessibility to Jobs
- 支撑：连续可达性指标能解释通勤方式分担，说明可达性不是描述性指标而是可进入解释模型的自变量。

### 本组 gap

GTFS 让「时刻表真实可达性」成为可能，等时圈也从静态走向分时；但多数应用止步于「某时刻的可达范围」或「服务缺口清单」，**没有把可达性与需求侧扰动（如降雨）放在同一分析框架里**。同时，可达性研究常用的仍是工作日峰值或全日平均，缺少与逐小时客流同一时间粒度的对齐。本文以 496 个父站、1,942 条中位运行时间边构建小时级可达图，正是为了让「可达性」能与「雨时客流」逐时对照。

---

## 四、LLM / Agent 辅助可视分析（6 条）

**[21]** NARECHANIA A, SRINIVASAN A, STASKO J. NL4DV: A toolkit for generating analytic specifications for data visualization from natural language queries[J]. IEEE Transactions on Visualization and Computer Graphics, 2021, 27(2): 369-379. DOI: 10.1109/TVCG.2020.3030378.

- EN: NL4DV: A Toolkit for Generating Analytic Specifications for Data Visualization from Natural Language Queries
- 支撑：NL2Vis 的主流路线是「自然语言 → 分析规格（而非直接出图）」，本文智能体输出规格再由前端渲染，属于同一技术谱系。

**[22]** HU K, BAKKER M A, LI S, et al. VizML: A machine learning approach to visualization recommendation[C]// Proceedings of the 2019 CHI Conference on Human Factors in Computing Systems. New York: ACM, 2019: 1-12. DOI: 10.1145/3290605.3300358.

- EN: VizML: A Machine Learning Approach to Visualization Recommendation
- 支撑：图表类型可由数据特征学习得到，但依赖可解释的特征工程与标注，说明「推荐」需要可审计的依据。

**[23]** DIBIA V, DEMIRALP C. Data2Vis: Automatic generation of data visualizations using sequence-to-sequence recurrent neural networks[J]. IEEE Computer Graphics and Applications, 2019, 39(5): 33-46. DOI: 10.1109/MCG.2019.2924636.

- EN: Data2Vis: Automatic Generation of Data Visualizations Using Sequence-to-Sequence Recurrent Neural Networks
- 支撑：端到端生成「图表规格」在技术上可行，规格化是自动化与可复现的前提。

**[24]** DIBIA V. LIDA: A tool for automatic generation of grammar-agnostic visualizations and infographics using large language models[C]// Proceedings of the 61st Annual Meeting of the Association for Computational Linguistics (Volume 3: System Demonstrations). Stroudsburg: ACL, 2023: 113-126. DOI: 10.18653/v1/2023.acl-demo.11.

- EN: LIDA: A Tool for Automatic Generation of Grammar-Agnostic Visualizations and Infographics Using Large Language Models
- 支撑：LLM 可在「语法无关」的统一抽象下生成图表与信息图，为多后端渲染提供了设计先例。

**[25]** WANG L, ZHANG S, WANG Y, et al. LLM4Vis: Explainable visualization recommendation using ChatGPT[C]// Proceedings of the 2023 Conference on Empirical Methods in Natural Language Processing: Industry Track. Stroudsburg: ACL, 2023: 675-692. DOI: 10.18653/v1/2023.emnlp-industry.64.

- EN: LLM4Vis: Explainable Visualization Recommendation Using ChatGPT
- 支撑：LLM 推荐图表时必须给出可解释理由；本文的「证据 chip」把理由进一步落到具体数据字段，是对这一要求的加强版。

**[26]** WANG C, THOMPSON J, LEE B. Data Formulator: AI-powered concept-driven visualization authoring[J]. IEEE Transactions on Visualization and Computer Graphics, 2024, 30(1): 1128-1138. DOI: 10.1109/TVCG.2023.3326585.

- EN: Data Formulator: AI-Powered Concept-Driven Visualization Authoring
- 支撑：概念驱动的 AI 辅助把「分析意图 → 数据变换 → 图表规格」串成多步流程，说明编排（而非单次推理）才是复杂分析的落点。

### 本组 gap

NL2Vis 与图表推荐已能生成可用的规格，LLM 也让「解释为什么选这张图」成为可能；但现有工作多为**单轮、单图、无状态**，评价指标集中在图表质量或推荐准确率，而非分析过程的可追溯性。可解释性通常表现为一段自然语言理由，很少回链到具体数据字段与计算口径。本文的四阶段编排（Profiler → ChartSelector → Diagnostician → Narrator）与证据 chip，尝试把「可解释」从话术变成可核对的引用。

---

## 五、中文文献（2 条）

**[27]** 龚健雅, 李小龙, 吴华意. 实时GIS时空数据模型[J]. 测绘学报, 2014, 43(3): 226-232. DOI: 10.13485/j.cnki.11-2089.2014.0033.

- EN: A Real-Time GIS Spatio-Temporal Data Model
- 支撑：实时 GIS 的时空数据模型是本文多源数据（客流、时刻表、气象、边界）统一组织与逐时可视化的概念底座。

**[28]** 王双. 时空叙事可视化理论与方法研究[J]. 测绘学报, 2019, 48(3): 401. DOI: 10.11947/j.AGCS.2019.20180164.

- EN: Research on Theories and Methods of Spatio-Temporal Narrative Visualization
- 支撑：时空立方体与时空叙事的可用性已有认知实验证据，支持本文「用矩阵与曲线而非纯 3D 动画」的编码取舍。

---

## 六、本文可直接引用的数据/系统来源

访问日期均为 **2026-12**。许可与字段以各站点当日说明为准；本论文只使用其中的公开、可再分发部分。

| # | 来源 | 用途 | URL | 访问日期 |
|---|---|---|---|---|
| D1 | MTA Subway Hourly Ridership（2020–2024，NY Open Data） | 424 个复合站的逐小时进出站客流（本研究 2024 年窗口 12.06 亿人次） | https://data.ny.gov/Transportation/MTA-Subway-Hourly-Ridership-2020-2024/wujg-7c2s （API：`https://data.ny.gov/resource/wujg-7c2s.json`） | 2026-12 |
| D2 | MTA Subway GTFS Static | 496 个父站、29 条线路、562,943 条停站记录；站间中位运行时间与换乘惩罚 | https://www.mta.info/developers （直链：`https://web.mta.info/developers/data/nyct/subway/google_transit.zip`） | 2026-12 |
| D3 | Citi Bike Trip Data | 2024-04 与 2024-10 共 833.4 万次有效行程，用于地铁—单车双模式对照 | https://citibikenyc.com/system-data （文件索引：`https://s3.amazonaws.com/tripdata/index.html`） | 2026-12 |
| D4 | Open-Meteo Historical Weather API（ERA5 / ERA5-Land 再分析） | 2024 全年 8,784 小时的降水、气温、湿度、风速 | https://open-meteo.com/en/docs/historical-weather-api （API：`https://archive-api.open-meteo.com/v1/archive`） | 2026-12 |
| D5 | ECMWF ERA5 hourly data on single levels（Copernicus CDS） | 气象变量的原始再分析来源与引用口径（DOI: 10.24381/cds.adbb2d47） | https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels | 2026-12 |
| D6 | NYC Department of City Planning（DCP）行政区划边界 | 五区底图与分区统计（TopoJSON，简化后 70 个多边形） | https://www.nyc.gov/site/planning/data-maps/open-data/districts-download-metadata.page | 2026-12 |

> 引用建议：正文表 1 与附录 A 用 D1–D6 的编号回链；方法节引用 D2 时注明「GTFS Static 快照日期」，引用 D4/D5 时注明「再分析数据，非地面站实测」。

---

## 七、核验说明

1. **核验方式**：每条英文文献以 DOI 反查 Crossref / OpenAlex / Semantic Scholar 的登记元数据，逐项比对题名、作者顺序、年份、卷、期、起止页；会议论文另核对论文集名称与页码。中文两条比对《测绘学报》官网给出的「引文格式」原句。
2. **易错点已校正**：Cools 等（2010）的合著者为 Moons、Creemers、Wets（非 Janssens）；Data2Vis 的卷期为 39(5): 33-46（非 39(3)）；Data Formulator 的正式卷期为 2024 年 30(1): 1128-1138。
3. **体例说明**：英文作者姓全大写、名取首字母，超过 3 人用「et al.」；中文作者按 GB/T 7714-2015 直接著录。期刊名在首次出现后使用全称，未采用缩写，便于查证。
4. **一处需要作者留意**：第 [7] 条为 2026 年新刊文章，页码 25 为文章号（article number），排版时可按目标期刊要求写作「3(1): 25」或「3: 25」。
