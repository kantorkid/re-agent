def get_text(response):
    text = ""
    for block in response.content:
        if block.type == "text":
            text = text + block.text
    if text == "":
        return None
    return text

