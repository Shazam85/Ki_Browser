fn main() {
    println!("cargo:rerun-if-env-changed=KII_BUILD");
    #[cfg(windows)]
    {
        let mut r = winresource::WindowsResource::new();
        r.set_icon_with_id("../assets/icon/app_icon.ico", "1");
        r.set("ProductName", "Kii");
        r.set("FileDescription", "Kii");
        r.compile().expect("rc");
    }
}
