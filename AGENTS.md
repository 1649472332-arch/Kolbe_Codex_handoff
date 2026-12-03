# 实物与模型预览规则

每次生成或修改需要实物预览的文件（如 `.stl`、`.step`、`.scad`、3D 装配演示 `.html` 或工程图纸）时，必须遵守以下约定：

1. **同步生成可交互 HTML Artifact 并直接嵌入对话（必须加载真实 STL 网格）**：
   - 除了在工作区保存原始 `.stl` / `.html` 文件外，必须使用 `write_file` 在当前对话的 Artifact 目录注册独立的 `.html` 预览文件（设置 `UserFacing: true, RequestFeedback: false`），内嵌**真实 STL 几何 + Three.js 离线渲染**（禁止用简化方块/示意图替代），并在回复中使用 `<agent-embed src="file:///..."></agent-embed>` 直接内嵌到对话中，同时提供侧边栏打开链接和**一键下载 STL** 按钮。
2. **将生成的 `.stl` 文件直接注册到对话 Artifact 目录并在回复中给出链接**：
   - 每次生成或更新 `.stl` 后，必须同步在当前对话的 Artifact 目录注册同名英文 `.stl`（`UserFacing: true, RequestFeedback: false`），让用户在对话中直接获取和下载。
3. **避免在 `file:///` 链接中对中文路径做 URL 编码**：
   - 若需要提供工作区文件链接，优先提供纯英文路径副本，防止客户端无法直接定位。
