.PHONY: check fmt clippy test audit deny bench coverage build doc wasm nostd msrv clean

check: fmt clippy test audit deny doc nostd

fmt:
	cargo fmt --all -- --check

clippy:
	cargo clippy --all-features --all-targets -- -D warnings
	cargo clippy --no-default-features --all-targets -- -D warnings

test:
	cargo test --all-features
	cargo test --no-default-features

audit:
	cargo audit

deny:
	cargo deny check

bench:
	./scripts/bench-history.sh

coverage:
	cargo llvm-cov --all-features --html --output-dir coverage/

build:
	cargo build --release --all-features

doc:
	RUSTDOCFLAGS="-D warnings" cargo doc --no-deps --all-features

wasm:
	rustup target add wasm32-unknown-unknown
	cargo build --lib --target wasm32-unknown-unknown

# Bare-metal build: fails if anything in the default dependency graph needs std.
nostd:
	rustup target add thumbv7em-none-eabihf
	cargo build --lib --no-default-features --target thumbv7em-none-eabihf
	cargo build --lib --no-default-features --features soorat-compat --target thumbv7em-none-eabihf

msrv:
	cargo +1.100 test --all-features
	cargo +1.100 test --no-default-features

clean:
	cargo clean
