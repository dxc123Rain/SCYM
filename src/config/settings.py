"""集中配置（Configuration）。

用 pydantic-settings 读取根目录的 .env 文件，把所有连接串、密钥集中暴露。
所有库连接只从这里读，禁止在业务代码里硬编码（把密码写死）。
没有 .env 也不会崩溃——全部给了默认值，对应模块在真正使用前才连接。
"""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",  # 多出来的变量忽略，不报错
    )

    # ===== 数据库（Database）连接配置 =====
    mysql_url: str = ""                       # MySQL（关系型数据库）
    milvus_host: str = "localhost"            # Milvus（向量数据库）主机
    milvus_port: int = 19530                 # Milvus 端口
    neo4j_uri: str = "bolt://localhost:7687"  # Neo4j（图数据库）地址
    neo4j_user: str = "neo4j"
    neo4j_password: str = ""
    redis_url: str = "redis://localhost:6379/0"  # Redis（缓存数据库）

    # ===== 鉴权（Authentication）=====
    jwt_secret: str = "change-me-to-a-long-random-string"  # 签发 token 的密钥

    # ===== 应用 =====
    log_level: str = "INFO"


# 全局唯一配置实例，别处直接 from src.config import settings 使用
settings = Settings()
