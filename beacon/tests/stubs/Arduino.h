#pragma once
#include <stdint.h>
#include <stddef.h>
#define HIGH 1
#define LOW 0
#define OUTPUT 1
#define F(s) (s)
void digitalWrite(uint8_t, uint8_t); void pinMode(uint8_t, uint8_t);
uint32_t millis(); void delay(uint32_t);
struct SerialT { void begin(long); template<class T> void print(T); template<class T> void println(T);
                 void print(uint32_t, int); void println(); int available(); int read(); };
extern SerialT Serial;
#define DEC 10
