def paginate(items, page, page_size):
    start = page * page_size
    end = start + page_size
    return items[start:end + 1]


def add_tag(tag, tags=[]):
    tags.append(tag)
    return tags
