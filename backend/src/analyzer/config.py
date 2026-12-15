from decimal import Decimal
from pathlib import Path

from pydantic import BaseModel, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=REPO_ROOT / ".env", extra="ignore")

    database_url: str = "postgresql+psycopg://analyzer:analyzer@localhost:5433/analyzer"
    hasdata_api_key: SecretStr = SecretStr("")


class Assumptions(BaseModel):
    """Defaults used when a listing doesn't provide a value. FEAT-02 adds the loan terms here."""

    monthly_rent_pct_of_price: Decimal = Decimal("0.007")
    annual_tax_pct_of_price: Decimal = Decimal("0.011")
    annual_insurance_pct_of_price: Decimal = Decimal("0.005")
    hoa_monthly: Decimal = Decimal("0")
