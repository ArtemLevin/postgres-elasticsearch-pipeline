from typing import List, Dict
from elasticsearch import Elasticsearch
from elastic_transport import ConnectionError
import backoff
import logging

from elasticsearch.helpers import bulk
from elasticsearch.exceptions import ElasticsearchException


class ElasticsearchLoader:
    """Класс для загрузки данных в Elasticsearch."""
    def __init__(self, host: str) -> None:
        """
        Инициализирует объект ElasticsearchLoader и подключается к Elasticsearch.

        :param host: Хост Elasticsearch (например, 'http://localhost:9200')
        """
        self.logger = logging.getLogger(__name__)
        self.host = host
        self.es = self._connect()

    @backoff.on_exception(backoff.expo, ConnectionError, max_time=60)
    def _connect(self) -> Elasticsearch:
        """
        Устанавливает соединение с Elasticsearch с повторными попытками.

        :return: Экземпляр клиента Elasticsearch
        """
        self.logger.info(f"Подключение к Elasticsearch: {self.host}")
        es = Elasticsearch(hosts=[self.host])
        # Проверяем доступность Elasticsearch
        if not es.ping():
            raise ConnectionError(f"Не удалось подключиться к Elasticsearch по адресу {self.host}")
        self.logger.info("Подключение к Elasticsearch успешно установлено.")
        return es

    @backoff.on_exception(backoff.expo, (ElasticsearchException, ConnectionError), max_time=60)
    def _bulk_load(self, actions: List[Dict]) -> None:
        """
        Выполняет загрузку данных в Elasticsearch с повторными попытками.

        :param actions: Список документов для загрузки в Elasticsearch
        """
        bulk(self.es, actions)

    @backoff.on_exception(backoff.expo, (ElasticsearchException, ConnectionError), max_time=60)
    def load_data(self, index: str, data: List[Dict]) -> None:
        """
        Загружает данные в Elasticsearch с повторными попытками.

        :param index: Название индекса в Elasticsearch
        :param data: Список документов для загрузки. Каждый документ — это словарь,
                     содержащий ключи 'id' и другие данные.
        """
        actions = [
            {
                "_index": index,
                "_id": item["id"],
                "_source": item
            }
            for item in data
        ]
        try:
            self._bulk_load(actions)
            self.logger.info(f"Загружено {len(data)} документов в индекс {index}.")
        except Exception as e:
            self.logger.error(f"Ошибка при загрузке данных в Elasticsearch: {e}")