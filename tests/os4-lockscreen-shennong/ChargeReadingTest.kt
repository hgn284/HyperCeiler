package com.sevtinge.hyperceiler.libhook.rules.systemui.lockscreen
import java.util.Locale

fun main() {
    val stock = "快速充电 53%"
    val reading = ChargeReadingOS4
    check(reading.append(stock, 1980000, 4200, 319, true, Locale.US) ==
        "$stock · 31.9 ℃\n1980 mA · 4.2 V · 8.32 W")
    check(reading.append(stock, -1980000, 4200, null, false, Locale.US) ==
        "$stock\n2.0 A · 4.2 V · 8.32 W")
    check(reading.append(stock, 1234000, 4100, Int.MIN_VALUE, false, Locale.GERMANY) ==
        "$stock\n1,2 A · 4,1 V · 5,06 W")
    for (bad in listOf(0, Int.MIN_VALUE)) check(reading.append(stock, bad, 4200, 320, true) == stock)
    for (bad in listOf(-1, 0, 4100000)) check(reading.append(stock, 100, bad, 320, true) == stock)
    check(reading.append("", 100, 4000, null, false) == "")
    check(listOf(-1, 2, 3, 6, 9, 12).map(reading::intervalMillis) ==
        listOf(1000L, 1000L, 1500L, 3000L, 4500L, 5000L))
    println("PASS charge display, sentinels, units, locale and half-second intervals")
}
