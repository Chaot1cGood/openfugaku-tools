//! Minimal ff80 identify probe: does the debug interface answer on the
//! normal-mode PTP device (04cb:030c), or only in service/debug mode?
//!
//! ff80_probe — discovers any 04cb camera, opens its first interface,
//! begins an ff80 session and reads Product and InternalVersion.
//!
//! Read-only: one session, two device-info queries, close.

use std::num::NonZeroU32;
use std::time::Duration;

use fujimod::usb::{
    connection::{self, Connection, DeviceFilter, TransferOptions},
    ff80::commands::info::InfoSelector,
};

fn main() {
    futures_lite::future::block_on(async {
        let devices = connection::discover(DeviceFilter::Fujifilm).await?;
        if devices.is_empty() {
            eprintln!("no Fujifilm camera");
            return Ok::<(), fujimod::usb::Error>(());
        }
        for device in &devices {
            println!(
                "device {:04x}:{:04x} bus {} ports {:?}",
                device.vendor_id(),
                device.product_id(),
                device.bus_id(),
                device.port_chain()
            );
        }
        let device = &devices[0];
        let selections = connection::interfaces(device).await?;
        println!("interfaces: {}", selections.len());
        let Some(selection) = selections.first() else {
            eprintln!("no interface");
            return Ok(());
        };
        let conn = Connection::open(
            device,
            *selection,
            TransferOptions {
                timeout: Duration::from_secs(5),
                max_reply_bytes: NonZeroU32::new(4096).unwrap(),
            },
        )
        .await?;
        println!("connection opened");
        let mut session = conn.begin_session(None).await?;
        println!("session begun");
        match session.device_info(InfoSelector::Product).await {
            Ok(info) => println!("PRODUCT: {}", info.text),
            Err(e) => println!("PRODUCT FAILED: {e:?}"),
        }
        match session.device_info(InfoSelector::InternalVersion).await {
            Ok(info) => println!("VERSION: {}", info.text),
            Err(e) => println!("VERSION FAILED: {e:?}"),
        }
        let _ = session.close().await;
        Ok(())
    })
    .unwrap();
}