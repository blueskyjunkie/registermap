//! Off-target behavioral tests for the CLI-generated Rust register map crate.
//!
//! These run against the crate built with `--features off-target`, which
//! backs every register with a `core::cell::Cell` instead of a raw pointer
//! (see `registermap/export/rust/output/templates/idiomatic/`), so the tests
//! run on the host with no embedded target/toolchain involved.
//!
//! Sample map field shapes (from `tests/ci/export/yaml/define_simple_register_map.py`):
//!   m1.r1.f1  -> 11-bit field, mask 0x7FF
//!   m2.r2.f2  ->  4-bit field, mask 0xF
//!   m2.r2.f3  ->  3-bit field, mask 0x7, shifted << 4
//!   m2.r3.f4  ->  2-bit field, mask 0x3, shifted << 2
//!   m2.r3.f5  ->  3-bit field, mask 0x7, shifted << 5
//!   m3.r2.f6  ->  4-bit field, mask 0xF
//!   m3.r4.f7  -> 32-bit field, mask 0xFFFFFFFF

use myregistermap::Peripherals;

#[test]
fn fresh_peripherals_read_back_as_all_zero() {
    let p = Peripherals::new_off_target();

    assert_eq!(p.m1.r1.read().f1().bits(), 0);
    assert_eq!(p.m2.r2.read().f2().bits(), 0);
    assert_eq!(p.m2.r2.read().f3().bits(), 0);
    assert_eq!(p.m2.r3.read().f4().bits(), 0);
    assert_eq!(p.m2.r3.read().f5().bits(), 0);
    assert_eq!(p.m3.r2.read().f6().bits(), 0);
    assert_eq!(p.m3.r4.read().f7().bits(), 0);
}

#[test]
fn m1_r1_f1_roundtrip_11_bit_field() {
    let p = Peripherals::new_off_target();

    p.m1.r1.write(|w| w.f1().bits(0x5AA));

    assert_eq!(p.m1.r1.read().f1().bits(), 0x5AA);
}

#[test]
fn m2_r2_f2_roundtrip_4_bit_field() {
    let p = Peripherals::new_off_target();

    p.m2.r2.write(|w| w.f2().bits(0xA));

    assert_eq!(p.m2.r2.read().f2().bits(), 0xA);
}

#[test]
fn m2_r2_f3_roundtrip_3_bit_field() {
    let p = Peripherals::new_off_target();

    p.m2.r2.write(|w| w.f3().bits(0x5));

    assert_eq!(p.m2.r2.read().f3().bits(), 0x5);
}

#[test]
fn m2_r3_f4_roundtrip_2_bit_field() {
    let p = Peripherals::new_off_target();

    p.m2.r3.write(|w| w.f4().bits(0x2));

    assert_eq!(p.m2.r3.read().f4().bits(), 0x2);
}

#[test]
fn m3_r4_f7_roundtrip_32_bit_field() {
    let p = Peripherals::new_off_target();

    p.m3.r4.write(|w| w.f7().bits(0xDEAD_BEEF));

    assert_eq!(p.m3.r4.read().f7().bits(), 0xDEAD_BEEF);
}

#[test]
fn write_starts_from_zero_and_clobbers_a_sibling_field() {
    // `.write()` builds its `w` from an all-zero bit pattern (per the
    // generated template), so a second `.write()` call that only touches
    // one field zeroes out whatever a prior `.write()` call put in a
    // sibling field of the same register.
    let p = Peripherals::new_off_target();

    p.m2.r2.write(|w| w.f2().bits(0xA));
    assert_eq!(p.m2.r2.read().f2().bits(), 0xA);

    p.m2.r2.write(|w| w.f3().bits(0x5));

    assert_eq!(
        p.m2.r2.read().f2().bits(),
        0,
        "second .write() call must have zeroed the sibling field"
    );
    assert_eq!(p.m2.r2.read().f3().bits(), 0x5);
}

#[test]
fn modify_starts_from_current_bits_and_preserves_a_sibling_field() {
    // `.modify()` builds its `w` from the register's CURRENT bits (unlike
    // `.write()`, which zeroes), so two separate `.modify()` calls that
    // each touch one field of the same register both survive.
    let p = Peripherals::new_off_target();

    p.m2.r2.modify(|_, w| w.f2().bits(0xA));
    p.m2.r2.modify(|_, w| w.f3().bits(0x5));

    assert_eq!(p.m2.r2.read().f2().bits(), 0xA);
    assert_eq!(p.m2.r2.read().f3().bits(), 0x5);
}

#[test]
fn narrow_field_write_truncates_an_out_of_range_value_to_its_mask() {
    // m2.r2.f2 is a 4-bit field (mask 0xF); the generated setter applies
    // `value & mask` before OR-ing it into the register bits.
    let p = Peripherals::new_off_target();

    p.m2.r2.write(|w| w.f2().bits(0xFF));

    assert_eq!(p.m2.r2.read().f2().bits(), 0xF);
}

#[test]
fn registers_and_modules_are_independent_of_one_another() {
    let p = Peripherals::new_off_target();

    p.m1.r1.write(|w| w.f1().bits(0x7FF));
    p.m2.r2.write(|w| w.f2().bits(0xF).f3().bits(0x7));
    p.m3.r4.write(|w| w.f7().bits(0xFFFF_FFFF));

    assert_eq!(p.m1.r1.read().f1().bits(), 0x7FF);
    assert_eq!(p.m2.r2.read().f2().bits(), 0xF);
    assert_eq!(p.m2.r2.read().f3().bits(), 0x7);
    assert_eq!(p.m3.r4.read().f7().bits(), 0xFFFF_FFFF);

    // Untouched registers/modules must remain at their reset value.
    assert_eq!(p.m2.r3.read().f4().bits(), 0);
    assert_eq!(p.m2.r3.read().f5().bits(), 0);
    assert_eq!(p.m3.r2.read().f6().bits(), 0);
}
