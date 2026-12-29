# Keep the subject line, with the rules of replace-text and those below applied, and the Co-Authored-By trailers.
# The bodies stay in the archive.
import re
rules = [
    (rb" ?\((?:the architect's ruling|[a-z ]*note)\)", b""),
    (rb"; the user: merge without review\)", b")"),
    (rb" ?\([a-z]+(?:-[a-z]+)* s-[0-9a-f]{8}(?: (?:step|item) [0-9][0-9a-z]*)?\)", b""),
    (rb"\([a-z]+(?:-[a-z]+)* s-[0-9a-f]{8}(?: (?:step|item) [0-9][0-9a-z]*)?[;,:] ", b"("),
    (rb"\((L12 expect-no-owner), [a-z]+(?:-[a-z]+)* s-[0-9a-f]{8}\)", rb"(\1)"),
    (rb" ?\(s-[0-9a-f]{8}\)", b""),
    (rb"\(s-[0-9a-f]{8}[;,:] ", b"("),
    (rb"; [a-z]+(?:-[a-z]+)* s-[0-9a-f]{8}(?: step [0-9])?\)", b")"),
    (rb" s-[0-9a-f]{8}", b""),
    (rb" \((?:<agent names>)\)", b""),
    (rb"; (?:<agent names>)\)", b")"),
    (rb"\((?:<agent names>)'s ", b"(the "),
    (rb"<an agent>'s review finding 3", b"a review finding"),
]
lines = commit.message.split(b"\n")
subject = lines[0]
for pattern, new in rules:
    subject = re.sub(pattern, new, subject)
trailers = [l for l in lines[1:] if l.startswith(b"Co-Authored-By:")]
commit.message = subject + b"\n" + (b"\n" + b"\n".join(trailers) + b"\n" if trailers else b"")
