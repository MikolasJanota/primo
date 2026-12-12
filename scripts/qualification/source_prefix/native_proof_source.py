"""Decode the private record stream written by Primo's checked QF_LRA exporter."""

from dataclasses import dataclass, field


@dataclass
class ProofSource:
    symbols: dict = field(default_factory=dict)
    assertions: list = field(default_factory=list)
    names: set = field(default_factory=set)


def read_source(stream):
    if stream.readline() != b"primo-proof-source-v1\n":
        raise ValueError("missing native proof source")

    def atom():
        length = int(stream.readline())
        if length < 0:
            raise ValueError("negative proof atom length")
        data = stream.read(length)
        if len(data) != length:
            raise ValueError("incomplete proof atom")
        return data.decode()

    source = ProofSource()
    while True:
        tag = stream.read(1)
        if tag == b"E":
            return source
        if tag == b"D":
            symbol, sort = atom(), atom()
            source.symbols[symbol.strip("|")] = sort
            source.names.add(symbol.strip("|"))
            continue
        if tag != b"A":
            raise ValueError("invalid proof source record")
        stack = []
        while True:
            tag = stream.read(1)
            if tag == b"[":
                stack.append([])
                continue
            if tag == b"]" and stack:
                node = stack.pop()
            elif tag == b"T":
                node = atom()
                source.names.add(node.strip("|"))
            else:
                raise ValueError("invalid proof assertion record")
            if not stack:
                source.assertions.append(node)
                break
            stack[-1].append(node)
