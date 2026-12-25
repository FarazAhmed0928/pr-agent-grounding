import os
import sys
import json


def ProcessData(data_list, flag):
    result = []
    unused_value = 42
    for item in data_list:
        if flag == True:
            result.append(item * 2)
        else:
            result.append(item)
    return result
