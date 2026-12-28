import time

import shortuuid

from django_unicorn.utils import generate_component_checksum


def sign_message(message, url):
    """
    Add the checksum for the component in the url, like it would be after the component is rendered.
    """

    checksum = generate_component_checksum(
        message["data"], component_id=message["id"], component_name=url.split("/message/")[-1]
    )
    _, *hash_and_epoch = message.get("meta", "").split(":")

    return {**message, "meta": ":".join([checksum, *hash_and_epoch])}


def post_and_get_response(
    client,
    *,
    url="",
    data=None,
    action_queue=None,
    component_id=None,
    hash=None,  # noqa: A002
    return_response=False,
):
    if not data:
        data = {}
    if not action_queue:
        action_queue = []
    if not component_id:
        component_id = shortuuid.uuid()[:8]

    meta = f":{hash or ''}:{time.time()}"

    message = {
        "actionQueue": action_queue,
        "data": data,
        "meta": meta,
        "id": component_id,
        "epoch": time.time(),
    }

    response = client.post(
        url,
        sign_message(message, url),
        content_type="application/json",
    )

    if return_response:
        return response

    try:
        return response.json()
    except TypeError:
        # Return the regular response if no JSON for HttpResponseNotModified
        return response
