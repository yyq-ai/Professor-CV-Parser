# 连字符判定记录（13 条，已固化）

> 2026-12-04 逐条审核确认：**7 条合并、6 条保留**，已写入 `cvparser/config.py` 的 `HYPHEN_DECISIONS`。
> 原始文本仍完整保留在每条记录的 `text_raw`（跨行形式 `xxx-\nyyy`），规范化结果只写在 `text_normalized` / `fields`。

| # | item_id | 位置 | 判定 | 结果 | 理由 |
|---|---|---|---|---|---|
| 1 | S11-0033 | p15 / b12 | 合并 | `am-plification` → `amplification` | 断词：amplification（multi-stage optical amplification） |
| 2 | S11-0047 | p16 / b6 | 保留 | `series-parallel` → `series-parallel` | 复合词：series-parallel 是并列结构术语 |
| 3 | S11-0064 | p17 / b3 | 合并 | `meta-verse` → `metaverse` | 断词：metaverse（industrial metaverse） |
| 4 | S11-0068 | p17 / b7 | 保留 | `light-based` → `light-based` | 复合词：structured light-based |
| 5 | S11-0074 | p17 / b13 | 合并 | `au-toencoder` → `autoencoder` | 断词：autoencoder（adversarial autoencoder） |
| 6 | S11-0080 | p17 / b19 | 合并 | `wa-ter` → `water` | 断词：water（water polo ball） |
| 7 | S11-0109 | p19 / b4 | 保留 | `dactylopteridae-inspired` → `dactylopteridae-inspired` | 复合词：术语 + inspired |
| 8 | S11-0176 | p22 / b10 | 合并 | `ma-chines` → `machines` | 断词：machines（hybrid machines） |
| 9 | S11-0198 | p23 / b13 | 保留 | `adjacent-frame` → `adjacent-frame` | 复合词：adjacent-frame guided |
| 10 | S11-0202 | p23 / b17 | 保留 | `de-occlusion` → `de-occlusion` | 复合词：de-occlusion 是任务名（去遮挡） |
| 11 | S11-0203 | p23 / b18 | 合并 | `diffeomor-phic` → `diffeomorphic` | 断词：diffeomorphic（ODE-driven diffeomorphic mappings） |
| 12 | S11-0222 | p24 / b16 | 合并 | `de-composition` → `decomposition` | 断词：decomposition（empirical mode decomposition） |
| 13 | S11-0267 | p27 / b10 | 保留 | `turning-mechanism` → `turning-mechanism` | 复合词：turning-mechanism |

---

## 逐条明细（含原文与标题变化）

### 1. S11-0033 — `am-plification`（合并）

- **位置**：page 15 / block 12（S11.4）
- **PDF 原文**：

  ```
  24. Zhengwei Li, Zhendan Zhang, Long Cheng, Muyuan Ma, “A microforce measurement device based on multi-stage optical am-
  plification,” IEEE Transactions on Instrumentation and Measurement, vol. 74, article no. 9546013, 2025.
  ```

- **判定**：合并 → `amplification`
- **当前标题**：A microforce measurement device based on multi-stage optical amplification
- **理由**：断词：amplification（multi-stage optical amplification）

### 2. S11-0047 — `series-parallel`（保留）

- **位置**：page 16 / block 6（S11.4）
- **PDF 原文**：

  ```
  38. Ning Sun, Zelong Wang, Long Cheng, Houcheng Li, Ben Niu, Xijin Sun, Ke Li, “Design and performance analysis of series-
  parallel self-aligning index finger exoskeleton,” IEEE Robotics and Automation Letters, vol. 10, no. 6, pp. 6456–6463, 2025.
  ```

- **判定**：保留 → `series-parallel`
- **当前标题**：Design and performance analysis of series-parallel self-aligning index finger exoskeleton
- **理由**：复合词：series-parallel 是并列结构术语

### 3. S11-0064 — `meta-verse`（合并）

- **位置**：page 17 / block 3（S11.4）
- **PDF 原文**：

  ```
  55. Shijie Qin, Houcheng Li, Long Cheng, “A hybrid controller for musculoskeletal robots targeting lifting tasks in industrial meta-
  verse,” IEEE Transactions on Cybernetics, vol. 54, no. 5, pp. 2708–2719, 2024.
  ```

- **判定**：合并 → `metaverse`
- **当前标题**：A hybrid controller for musculoskeletal robots targeting lifting tasks in industrial metaverse
- **理由**：断词：metaverse（industrial metaverse）

### 4. S11-0068 — `light-based`（保留）

- **位置**：page 17 / block 7（S11.4）
- **PDF 原文**：

  ```
  59. Yaming Ou, Junfeng Fan, Chao Zhou, Long Cheng, Min Tan, “Water-MBSL: underwater movable binocular structured light-
  based high-precision dense reconstruction framework,” IEEE Transactions on Industrial Informatics, vol. 20, no. 4, pp.
  ```

- **判定**：保留 → `light-based`
- **当前标题**：Water-MBSL: underwater movable binocular structured light-based high-precision dense reconstruction framework
- **理由**：复合词：structured light-based

### 5. S11-0074 — `au-toencoder`（合并）

- **位置**：page 17 / block 13（S11.4）
- **PDF 原文**：

  ```
  65. Yongxiang Zou, Long Cheng, Lijun Han, “Reconstruction of incomplete surface electromyography based on an adversarial au-
  toencoder network,” Biomedical Signal Processing and Control, vol. 86, article no. 105804, 2023.
  ```

- **判定**：合并 → `autoencoder`
- **当前标题**：Reconstruction of incomplete surface electromyography based on an adversarial autoencoder network
- **理由**：断词：autoencoder（adversarial autoencoder）

### 6. S11-0080 — `wa-ter`（合并）

- **位置**：page 17 / block 19（S11.4）
- **PDF 原文**：

  ```
  71. Tiandong Zhang, Rui Wang, Shuo Wang, Yu Wang, Long Cheng, Gang Zheng, Min Tan, “Autonomous skill learning of wa-
  ter polo ball heading for a robotic fish: curriculum and verification,” IEEE Transactions on Cognitive and Developmental
  ```

- **判定**：合并 → `water`
- **当前标题**：Autonomous skill learning of water polo ball heading for a robotic fish: curriculum and verification
- **理由**：断词：water（water polo ball）

### 7. S11-0109 — `dactylopteridae-inspired`（保留）

- **位置**：page 19 / block 4（S11.4）
- **PDF 原文**：

  ```
  100. Tiandong Zhang, Rui Wang, Yu Wang, Long Cheng, Shuo Wang, Min Tan, “Design and locomotion control of a dactylopteridae-
  inspired biomimetic underwater vehicle with hybrid propulsion,” IEEE Transactions on Automation Science and Engineer-
  ```

- **判定**：保留 → `dactylopteridae-inspired`
- **当前标题**：Design and locomotion control of a dactylopteridae-inspired biomimetic underwater vehicle with hybrid propulsion
- **理由**：复合词：术语 + inspired

### 8. S11-0176 — `ma-chines`（合并）

- **位置**：page 22 / block 10（S11.4）
- **PDF 原文**：

  ```
  167. Long Cheng, Yingzi Lin, Zeng-Guang Hou, Min Tan, Jian Huang, Wenjun Zhang, “Adaptive tracking control of hybrid ma-
  chines: a closed-chain five-bar mechanism case,” IEEE/ASME Transactions on Mechatronics, vol. 16, no. 6, pp. 1155–1163,
  ```

- **判定**：合并 → `machines`
- **当前标题**：Adaptive tracking control of hybrid machines: a closed-chain five-bar mechanism case
- **理由**：断词：machines（hybrid machines）

### 9. S11-0198 — `adjacent-frame`（保留）

- **位置**：page 23 / block 13（S11.5）
- **PDF 原文**：

  ```
  1. Xujie Gao, Yifan Wang, Kehu YANG,  Long Cheng, “STF-DiaNet: A spatial-frequency and temporal fusion network for adjacent-
  frame guided diaphragm ultrasound segmentation,” in Proceedings of the 16th International Conference on Information
  ```

- **判定**：保留 → `adjacent-frame`
- **当前标题**：STF-DiaNet: A spatial-frequency and temporal fusion network for adjacent-frame guided diaphragm ultrasound segmentation
- **理由**：复合词：adjacent-frame guided

### 10. S11-0202 — `de-occlusion`（保留）

- **位置**：page 23 / block 17（S11.5）
- **PDF 原文**：

  ```
  5. Haoqian Song, Long Cheng, Xuchen Liu, Junjie Wen, Jinqiang Cui, “A unified framework for occlusion reasoning and de-
  occlusion in open scene understanding,” in Proceedings of 2026 IEEE World Congress on Computational Intelligence,
  ```

- **判定**：保留 → `de-occlusion`
- **当前标题**：A unified framework for occlusion reasoning and de-occlusion in open scene understanding
- **理由**：复合词：de-occlusion 是任务名（去遮挡）

### 11. S11-0203 — `diffeomor-phic`（合并）

- **位置**：page 23 / block 18（S11.5）
- **PDF 原文**：

  ```
  6. Haoyu Zhang, Long Cheng, “Learning dynamical system-based robot motions from demonstrations via ODE-driven diffeomor-
  phic mappings,” in Proceedings of 2026 IEEE International Conference on Robotics and Automation, Vienna Austria,
  ```

- **判定**：合并 → `diffeomorphic`
- **当前标题**：Learning dynamical system-based robot motions from demonstrations via ODE-driven diffeomorphic mappings
- **理由**：断词：diffeomorphic（ODE-driven diffeomorphic mappings）

### 12. S11-0222 — `de-composition`（合并）

- **位置**：page 24 / block 16（S11.5）
- **PDF 原文**：

  ```
  25. Chenguang Li, Hongjun Yang, Long Cheng, Fubiao Huang, “A time-series augmentation method based on empirical mode de-
  composition and integrated LSTM neural network,” in Proceedings of the 44th Annual International Conference of the
  ```

- **判定**：合并 → `decomposition`
- **当前标题**：A time-series augmentation method based on empirical mode decomposition and integrated LSTM neural network
- **理由**：断词：decomposition（empirical mode decomposition）

### 13. S11-0267 — `turning-mechanism`（保留）

- **位置**：page 27 / block 10（S11.5）
- **PDF 原文**：

  ```
  70. Xiang Dong, Henghui Sun, Zengfu Wang, Long Cheng, “Design and dynamic analysis for Amoeba-like robot’s turning-
  mechanism applied with spring and damp system,” Proceedings of 2016 IEEE Interactional Conference on Advanced
  ```

- **判定**：保留 → `turning-mechanism`
- **当前标题**：Design and dynamic analysis for Amoeba-like robot’s turning-mechanism applied with spring and damp system
- **理由**：复合词：turning-mechanism
