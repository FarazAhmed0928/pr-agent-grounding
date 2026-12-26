import re
from collections import Counter
from typing import List, Tuple


def most_frequent_words(file_path: str, top_n: int = 10) -> List[Tuple[str, int]]:
    """
    Counts the most frequent words in a text file.

    Args:
        file_path: Path to the text file.
        top_n: Number of most frequent words to return.

    Returns:
        A list of (word, count) tuples sorted by frequency in descending order.
    """
    word_counts = Counter()
    # Matches words (including Unicode characters and internal apostrophes like "don't")
    word_pattern = re.compile(r"\b\w+(?:'\w+)?\b")

    with open(file_path, "r", encoding="utf-8") as file:
        for line in file:
            words = word_pattern.findall(line.lower())
            word_counts.update(words)

    return word_counts.most_common(top_n)


# Example usage:
if __name__ == "__main__":
    top_words = most_frequent_words("sample.txt", top_n=5)
    for word, count in top_words:
        print(f"{word}: {count}")
