from elasticsearch import Elasticsearch
from elastic_transport import ConnectionError
import backoff
import logging

from elasticsearch.helpers import bulk


class ElasticsearchLoader:
    """Класс для загрузки данных в Elasticsearch."""
    def __init__(self, host: str):
        self.logger = logging.getLogger(__name__)
        self.host = host
        self.es = self._connect()

    @backoff.on_exception(backoff.expo, ConnectionError, max_time=60)
    def _connect(self):
        """Устанавливает соединение с Elasticsearch с повторными попытками."""
        self.logger.info(f"Подключение к Elasticsearch: {self.host}")
        es = Elasticsearch(hosts=[self.host])
        # Проверяем доступность Elasticsearch
        if not es.ping():
            raise ConnectionError(f"Не удалось подключиться к Elasticsearch по адресу {self.host}")
        self.logger.info("Подключение к Elasticsearch успешно установлено.")
        return es

    def load_data(self, index: str, data: list):
        """Загружает данные в Elasticsearch."""
        actions = [
            {
                "_index": index,
                "_id": item["id"],
                "_source": item
            }
            for item in data
        ]
        bulk(self.es, actions)
        self.logger.info(f"Загружено {len(data)} документов в индекс {index}.")