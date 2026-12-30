use base::config::keys;
use hbb_common::config;

// Written by branding/apply_brand.py from branding/brand.json.
const APP_NAME: &str = "RojaDesk";
const SERVER: &str = "";
const SERVER_PUBLIC_KEY: &str = "";
const HIDE_ACCOUNT: bool = true;

/// Must run before the first `Config` access: the config path contains the app name.
pub fn apply() {
    *config::APP_NAME.write().unwrap() = APP_NAME.to_owned();
    if !SERVER.is_empty() {
        let mut settings = config::DEFAULT_SETTINGS.write().unwrap();
        settings.insert(
            keys::OPTION_CUSTOM_RENDEZVOUS_SERVER.to_owned(),
            SERVER.to_owned(),
        );
        settings.insert(keys::OPTION_KEY.to_owned(), SERVER_PUBLIC_KEY.to_owned());
    }
    if HIDE_ACCOUNT {
        config::HARD_SETTINGS
            .write()
            .unwrap()
            .insert("disable-account".to_owned(), "Y".to_owned());
    }
}
