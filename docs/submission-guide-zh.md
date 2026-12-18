# Kaggle 填写指南

当前为开发版。正式提交前必须完成真实评测、生成 artifacts 和两张实验图，
补全英文正文并提交最终代码。不要把草稿中的待填内容当成实验结论。

- Title：Loadpath: An Evidence-Driven Engineering Agent
- Subtitle：A tool-using engineering harness with source inspection, reproducible calculations, and independent deliverable review.
- Writeup URL：loadpath-engineering-agent
- Card and Thumbnail Image：上传 figures/cover.png（560 × 280）。
- Track：Main Track。
- Media Gallery：上传 figures/architecture.svg 的 PNG 版本，以及实测生成的
  score-cost.svg、failure-breakdown.svg 的 PNG 版本。可同时在正文插入图片。
- Project Links：https://github.com/Mr-dong/loadpath-engineering-agent
- Project Description：以 docs/writeup-draft.md 为基础，补齐五项评分所需的
  实验与案例，控制在 2,000 词以内。正文第一行附近填写最终完整 commit SHA。
- Files：可选，代码和 artifacts 通过 GitHub 仓库提供。
- DOI Citation：按个人意愿选择。

提交前执行官方 kit check、kit artifacts，并确认最终 SHA 对应已推送的提交。
Kaggle 中点击 Submit，确认状态为已提交。截止时间为 2027-01-05 23:59 UTC。

## 尚缺的外部条件

需要 Docker、Hugging Face 数据集访问权限及读取令牌、可用的模型代理和判分模型。
密钥仅放在本机环境或仓库外的 env 文件。若使用付费模型，请先确认预算。
