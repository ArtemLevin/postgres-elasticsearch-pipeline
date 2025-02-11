import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
from pydantic import BaseSettings
import logging

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Класс для управления настройками через Pydantic
class Settings(BaseSettings):
    POSTGRES_NAME: str
    POSTGRES_USER: str
    POSTGRES_PASSWORD: str
    POSTGRES_HOST: str
    POSTGRES_PORT: int

    class Config:
        env_file = ".env"  # Указываем путь к файлу с переменными окружения


# SQL-запрос для создания таблицы
CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS movies (
    id UUID PRIMARY KEY,
    imdb_rating REAL,
    genres JSONB NOT NULL,
    title VARCHAR(255) NOT NULL,
    description TEXT,
    directors JSONB NOT NULL,
    actors JSONB NOT NULL,
    writers JSONB NOT NULL
);
"""


def create_database_and_table():
    """Создаёт базу данных и таблицу movies."""
    settings = Settings()  # Загружаем настройки из .env

    try:
        # Подключаемся к PostgreSQL
        conn = psycopg2.connect(
            dbname="postgres",
            user=settings.POSTGRES_USER,
            password=settings.POSTGRES_PASSWORD,
            host=settings.POSTGRES_HOST,
            port=settings.POSTGRES_PORT
        )
        conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)  # Для создания базы данных
        cursor = conn.cursor()

        # Создаём базу данных, если её нет
        cursor.execute(f"CREATE DATABASE {settings.POSTGRES_NAME};")
        logger.info(f"База данных {settings.POSTGRES_NAME} успешно создана.")
    except psycopg2.errors.DuplicateDatabase:
        logger.warning(f"База данных {settings.POSTGRES_NAME} уже существует.")
    except Exception as e:
        logger.error(f"Ошибка при создании базы данных: {e}")
    finally:
        cursor.close()
        conn.close()

    # Подключаемся к созданной базе данных и создаём таблицу
    try:
        conn = psycopg2.connect(
            dbname=settings.POSTGRES_NAME,
            user=settings.POSTGRES_USER,
            password=settings.POSTGRES_PASSWORD,
            host=settings.POSTGRES_HOST,
            port=settings.POSTGRES_PORT
        )
        cursor = conn.cursor()

        # Выполняем SQL-запрос для создания таблицы
        cursor.execute(CREATE_TABLE_SQL)
        conn.commit()
        logger.info("Таблица movies успешно создана.")
    except Exception as e:
        logger.error(f"Ошибка при создании таблицы: {e}")
    finally:
        cursor.close()
        conn.close()


if __name__ == "__main__":
    create_database_and_table()