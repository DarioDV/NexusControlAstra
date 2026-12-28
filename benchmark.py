"""Misura un processo già avviato, separando il costo del campionatore."""
import argparse
import time
import psutil


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("pid", type=int)
    parser.add_argument("--seconds", type=int, default=60)
    args = parser.parse_args()
    if args.seconds < 1:
        parser.error("Durata minima 1 s")
    process = psutil.Process(args.pid)
    samples = []
    process.cpu_percent()
    for _ in range(args.seconds):
        time.sleep(1)
        samples.append(process.memory_info().rss / 1000000)
    cpu = process.cpu_percent()
    print(f"CPU media macchina {cpu / psutil.cpu_count():.3f}% (singolo core {cpu:.3f}%)")
    print(f"RAM RSS media {sum(samples)/len(samples):.2f} MB, massimo {max(samples):.2f} MB")


if __name__ == "__main__":
    main()
