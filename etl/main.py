import logging
from settings import settings
from state_manager import StateManager
from postgres_extractor import PostgresExtractor
from data_transformer import DataTransformer
from elasticsearch_loader import ElasticsearchLoader
from etl_service import ETLService

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    # Инициализация компонентов
    state_manager = StateManager(settings.state_file)
    extractor = PostgresExtractor({
        "dbname": settings.postgres_name,
        "user": settings.postgres_user,
        "password": settings.postgres_password,
        "host": settings.postgres_host,
        "port": settings.postgres_port,
    })
    transformer = DataTransformer()
    loader = ElasticsearchLoader(settings.elastic_host)
    etl_service = ETLService(
        extractor,
        transformer,
        loader,
        state_manager,
        settings.movies_query,
        settings.movies_index
    )

    # Запуск ETL
    etl_service.run()