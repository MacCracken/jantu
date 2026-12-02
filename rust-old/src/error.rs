use alloc::string::String;
use serde::{Deserialize, Serialize};
use thiserror::Error;

/// Errors produced by jantu operations.
///
/// # Examples
///
/// ```
/// use jantu::JantuError;
///
/// let err = JantuError::InvalidDrive("negative hunger".into());
/// assert!(err.to_string().contains("negative hunger"));
/// ```
#[derive(Debug, Clone, PartialEq, Eq, Error, Serialize, Deserialize)]
#[non_exhaustive]
pub enum JantuError {
    /// An invalid or unrecognized behavior was requested.
    #[error("invalid behavior: {0}")]
    InvalidBehavior(String),
    /// A drive value was out of range or otherwise invalid.
    #[error("invalid drive: {0}")]
    InvalidDrive(String),
    /// A social state transition was invalid.
    #[error("invalid social state: {0}")]
    InvalidSocialState(String),
    /// A numerical computation produced an invalid result.
    #[error("computation error: {0}")]
    ComputationError(String),
}

/// Convenience alias for `core::result::Result<T, JantuError>`.
pub type Result<T> = core::result::Result<T, JantuError>;

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn error_display() {
        let e = JantuError::InvalidBehavior("unknown instinct".into());
        assert!(e.to_string().contains("unknown instinct"));
    }

    #[test]
    fn serde_roundtrip_jantu_error() {
        for e in [
            JantuError::InvalidBehavior("a".into()),
            JantuError::InvalidDrive("b".into()),
            JantuError::InvalidSocialState("c".into()),
            JantuError::ComputationError("d".into()),
        ] {
            let json = serde_json::to_string(&e).unwrap();
            let e2: JantuError = serde_json::from_str(&json).unwrap();
            assert_eq!(e, e2);
        }
    }

    #[test]
    fn implements_core_error() {
        fn assert_error<E: core::error::Error>() {}
        assert_error::<JantuError>();
    }
}
