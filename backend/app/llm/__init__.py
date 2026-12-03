"""
概览 / Overview
---------------
大模型适配层（阶段 3a）：业务代码只依赖 provider.py 里的 LLMProvider 接口，具体实现（OpenAI、测试用假实现）
可以替换；factory.py 按配置选择实现。用量记录在 app/services/llm_usage.py。
LLM adapter layer: business code depends only on the LLMProvider contract in provider.py; implementations
(OpenAI, a test fake) are swappable and factory.py picks one from settings. Usage logging lives in
app/services/llm_usage.py.

包含 / Contents
- provider：接口与数据结构。/ the contract and data types.
- openai_provider：OpenAI 实现。/ the OpenAI implementation.
- fake_provider：测试用假实现。/ a fake for tests.
- factory：按配置构建实现。/ builds the configured provider.
"""
