from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "AAFEP"
    app_env: str = "local"
    debug: bool = True

    ocr_enabled: bool = False
    tesseract_cmd: str = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

    main_fio_min_confidence: float = 0.85
    attachment_match_min_score: float = 0.40
    human_review_confidence: float = 0.60
    ocr_min_confidence: float = 0.70

    max_fio_candidates: int = 5
    context_window_chars: int = 150

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()