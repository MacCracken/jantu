use tracing_subscriber::EnvFilter;

/// Error returned by [`try_init`], e.g. when a global tracing subscriber is already set.
pub type InitError = Box<dyn std::error::Error + Send + Sync + 'static>;

/// Initialize the jantu tracing subscriber.
///
/// Reads the `JANTU_LOG` environment variable for filter directives
/// (e.g. `JANTU_LOG=debug`). Falls back to `warn` level if unset or invalid.
///
/// Does nothing if a global subscriber is already installed (for example by the
/// host application) — it never panics. Use [`try_init`] to observe that case.
///
/// Requires the `logging` feature (which implies `std`).
pub fn init() {
    let _ = try_init();
}

/// Initialize the jantu tracing subscriber, reporting whether it was installed.
///
/// Same configuration as [`init`]. Returns an error if a global subscriber has
/// already been set.
///
/// ```
/// // The first call may succeed; any later call reports the existing subscriber.
/// let _ = jantu::logging::try_init();
/// assert!(jantu::logging::try_init().is_err());
/// ```
pub fn try_init() -> Result<(), InitError> {
    let filter = EnvFilter::try_from_env("JANTU_LOG").unwrap_or_else(|_| EnvFilter::new("warn"));
    tracing_subscriber::fmt().with_env_filter(filter).try_init()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn repeated_init_does_not_panic() {
        // Regression: `init()` used `.init()`, which panics when a global
        // subscriber already exists.
        init();
        init();
        assert!(try_init().is_err());
    }
}
