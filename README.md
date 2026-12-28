# crib-log

The [Crib Protocol](https://github.com/RunTimeAdmin/cribprotocol) test log, origin `cribprotocol.com/log/test-1`. Use it to try the tools, and don't rely on anything in it. It holds signed checkpoints and the sidecars and withdrawals they cover, laid out as in [spec section 7.1](https://cribprotocol.com/spec.html#71-entries-and-checkpoints):

- `entries.txt`: one entry per line, the SHA-256 of each document's signed payload
- `checkpoints/<size>`: the log operator's signed checkpoint for each size, with witness cosignatures
- `fresh/<size>`: witnesses' refresh cosignatures on the latest checkpoint
- `sidecars/`, `withdrawals/`: every logged document, published in full

Log operator key: `ed25519:f275631534b7859a3700112e2911816b81ddb97e0b0f7fd576c7f27d12e89349`. Check it against [cribprotocol.com/keys.html](https://cribprotocol.com/keys.html) and [KEYS.md](https://github.com/RunTimeAdmin/cribprotocol/blob/main/KEYS.md) before you trust it.

## Reading it

Clone this repository and point `crib verify --log` at it ([Try it](https://github.com/RunTimeAdmin/cribprotocol#try-it) has a full example), with these lines in your policy:

```
log cribprotocol.com/log/test-1 ed25519:f275631534b7859a3700112e2911816b81ddb97e0b0f7fd576c7f27d12e89349
witness <name> ed25519:<a witness key you trust>
```

A verifier checks every checkpoint and every published document, and refuses the whole log if anything fails (spec 7.3).

## What goes in

There is no public submission (spec 7.1): the operator decides what is appended. Witnesses add cosignatures by pull request, and the log check on each one refuses any change but added cosignatures. Nothing is ever removed or rewritten; a document is taken back only by a withdrawal appended after it.

## Witnesses

Five test and staging witnesses from the [witness-network.org](https://witness-network.org/) testing list cosign this log. Their cosignatures are in `checkpoints/`. To count one, add its line to your policy:

```
witness rgdd.se/poc-witness ed25519:28c92a5a3a054d317c86fc2eeb6a7ab2054d6217100d0be67ded5b74323c5806
witness witness.stagemole.eu ed25519:4a921b7caef58ae670cdc11ef4184f1c058f7b9259a9107a969f69fa54aa496f
witness markovianprotocol.com/witness ed25519:928b97cac160cd2853149a5a1f6b8d395d4e9ac4a588ff4965481a069c03d5c2
witness staging.witness.transparency.goog/ring-any-bells ed25519:6e494e92dcdc526dc33821d54bfe41e973f6a78e1f66df5a34b5b34b3ecb8acb
witness witness.navigli.sunlight.geomys.org ed25519:dcbf728e02d479f5a7e20dc09adf525833ed6e797526517aeb07fc6854849fc6
```

Check each key against its operator's own page before you put it in a policy. A cosignature from one of these says the checkpoint extends the last one that witness saw. `crib verify --log` checks for itself that every document is published. Don't let `log-fresh` pass on these witnesses alone, since anyone can have them refresh an old copy.

To witness this log by pull request instead, see [WITNESS.md](WITNESS.md).

## Licence

[Apache License 2.0](LICENSE), the same as the code and test vectors in [cribprotocol](https://github.com/RunTimeAdmin/cribprotocol).
