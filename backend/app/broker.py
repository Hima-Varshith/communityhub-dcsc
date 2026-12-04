import json
import os

import pika

def event_queue() -> str:
    return os.getenv("RABBITMQ_QUEUE", "communityhub.events")


def failed_queue() -> str:
    return os.getenv("RABBITMQ_FAILED_QUEUE", "communityhub.failed")


def open_channel():
    parameters = pika.URLParameters(os.environ["RABBITMQ_URL"])
    parameters.heartbeat = 30
    parameters.blocked_connection_timeout = 10
    connection = pika.BlockingConnection(parameters)
    channel = connection.channel()
    channel.queue_declare(queue=event_queue(), durable=True)
    channel.queue_declare(queue=failed_queue(), durable=True)
    channel.confirm_delivery()
    return connection, channel


def publish_bytes(channel, queue: str, body: bytes, attempt: int = 1) -> None:
    channel.basic_publish(
        exchange="",
        routing_key=queue,
        body=body,
        properties=pika.BasicProperties(
            content_type="application/json",
            delivery_mode=2,
            headers={"attempt": attempt},
        ),
        mandatory=True,
    )


def publish(channel, queue: str, event: dict, attempt: int = 1) -> None:
    publish_bytes(channel, queue, json.dumps(event).encode("utf-8"), attempt)
