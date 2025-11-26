from myo import *
import datetime
import math
import logging
import argparse
import time
import sys
import pyaudio
import wave
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
%matplotlib inline

# from IPython.display import clear_output
from threading import Thread
from multiprocessing import Process
from os import listdir
from pythonosc import osc_message_builder
from pythonosc import udp_client

WAVE_OUTPUT_FILENAME = 'test'
FORMAT = pyaudio.paInt16
CHANNELS = 1
DEVICE_INDEX = 0
RATE = 48000
CHUNK = 64
RECORD_SECONDS = 5
BPM = 70
PORT = 57120

TTY = [f for f in listdir("/dev") if f.startswith("tty.usbmodem")]
print(TTY)

MAC = []
try:
    for tty in TTY: # search every usb adapter
        mac = Myo(adapter=BT(tty="/dev/"+tty, baudrate=115200)).find_mac()
        print("In tty {} we found {}".format(tty, mac))
        for m in mac:
            if m not in MAC:
                MAC.append(m)
except:
    # Hard-coding
    MAC = ["d0:8d:fc:7f:f5:f1", "d9:db:d4:2b:d4:17"]

print(MAC)
print("\n\n\nIf the the number is not correct, try to adjust Myo connection and do it again.\n\n\n")

myo = []
osc_client = udp_client.SimpleUDPClient("localhost", PORT)

def proc_emg(index):
    def handler(emg_data):
        address = "/emg"+str(index)
        osc_client.send_message(address, emg_data)
        
    return handler # should return the function so the *index can be identical

def proc_imu(index):
    def handler(quat_data, acc_data, gyro_data):
        address = "/acc"+str(index)
        osc_client.send_message(address, acc_data)
    return handler

def init_myo(index, time):
    m = Myo(adapter=BT(tty="/dev/"+TTY[index], baudrate=115200), start_time=time)

#     m.add_emg_handler(proc_emg(index))
#     m.add_imu_handler(proc_imu(index))

    m.connect(address=MAC[index])
    m.sleep_mode(1)
    m.set_mode(EMG_Mode.send_emg.value, IMU_Mode.send_data.value, Classifier_Mode.disabled.value)
    m.vibrate(1)
    myo.append(m)

def run_myo(index):
    try:
        print("myo {} starts at: {}".format(index, time.time()-TIME) )
        while True:
            myo[index].run()
    except KeyboardInterrupt:
        myo[index].emg_to_csv()
        myo[index].imu_to_csv()
        myo[index].disconnect()
        print("\nDisconnected")
    finally:
        pass

def record():

    Recordframes = []
    audio = pyaudio.PyAudio()
    index = DEVICE_INDEX
    stream = audio.open(format=FORMAT, channels=CHANNELS,
                rate=RATE, input=True,input_device_index = index,
                frames_per_buffer=CHUNK)
    
    middle_time = time.time()
    audio_start = middle_time - TIME

    print ("Audio recording starts at: ", audio_start)
    try:        
        while True:
            data = stream.read(CHUNK)        
            Recordframes.append(data)
    except KeyboardInterrupt:
        pass
    finally:
        print ("recording stopped")
        stream.stop_stream()
        stream.close()
        audio.terminate()
        waveFile = wave.open('./data/'+WAVE_OUTPUT_FILENAME+'.wav', 'wb')
        waveFile.setnchannels(CHANNELS)
        waveFile.setsampwidth(audio.get_sample_size(FORMAT))
        waveFile.setframerate(RATE)
        waveFile.writeframes(b''.join(Recordframes))
        waveFile.close()
        
        file=open('./data/audio_start.txt','w')
        file.write(str(audio_start))
        file.close()
        
        print("total proccessing time:", time.time() - middle_time )
        
def metro():
    timeline = []
    beat = 0
    try:
        while True:
            osc_client.send_message("/metro", beat)
            t = time.time()
            timeline.append(t-TIME)
            if beat < 3:
                beat += 1
            else:
                beat = 0
            time.sleep(60/BPM)
    except KeyboardInterrupt:
        pass
    finally:
        file=open('./data/timeline.txt','w')
        file.write( str(timeline).replace('[','').replace(']','') )
        file.close()
        
TIME = time.time()
init_myo(0, TIME)
init_myo(1, TIME)

myo_1 = Process(target=run_myo, args=(0,))
myo_2 = Process(target=run_myo, args=(1,))
rec = Process(target=record, args=())
metro = Process(target=metro, args=())

try:
    myo_1.start()
    myo_2.start()
    rec.start()
    metro.start()
    
    metro.join()
    rec.join()
    myo_2.join()
    myo_1.join()
except KeyboardInterrupt:
#     osc_client.send_message("/metro", 0)
    pass