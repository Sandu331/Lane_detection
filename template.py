import cv2
import numpy as np

cam = cv2.VideoCapture('Lane Detection Test Video 01.mp4')

left_top = 0, 0
left_bottom = 0, 0
right_top = 0, 0
right_bottom = 0, 0

import time
prev_time = time.time()

while True:

    ret, frame = cam.read()

    if ret is False:
        break

    # Ex 2: shrink the frame
    height, width, _ = frame.shape
    new_width = int(width / 4)
    new_height = int(height / 4)
    small_frame = cv2.resize(frame, (new_width, new_height))

    # Ex 3: convert to grayscale
    grayscale_frame = cv2.cvtColor(small_frame, cv2.COLOR_BGR2GRAY)

    # Ex 4: select only the road (trapezoid)
    upper_left = (int(new_width * 0.45), int(new_height * 0.75))
    upper_right = (int(new_width * 0.55), int(new_height * 0.75))
    lower_left = (0, new_height)
    lower_right = (new_width, new_height)

    trapezoid_bounds = np.array([upper_right, upper_left, lower_left, lower_right], dtype=np.int32)

    trapezoid_frame = np.zeros((new_height, new_width), dtype=np.uint8)
    cv2.fillConvexPoly(trapezoid_frame, trapezoid_bounds, 1)

    road_frame = grayscale_frame * trapezoid_frame

    # Ex 5: top-down view
    trapezoid_bounds_float = np.float32(trapezoid_bounds)
    frame_bounds = np.array([
        (new_width, 0),
        (0, 0),
        (0, new_height),
        (new_width, new_height)
    ], dtype=np.float32)

    magic_matrix = cv2.getPerspectiveTransform(trapezoid_bounds_float, frame_bounds)
    top_down_frame = cv2.warpPerspective(road_frame, magic_matrix, (new_width, new_height))

    # Ex 6: blur
    blurred_frame = cv2.blur(top_down_frame, ksize=(5, 5))

    # Ex 7: edge detection (Sobel)
    sobel_vertical = np.float32([[-1, -2, -1],
                                  [0, 0, 0],
                                  [1, 2, 1]])
    sobel_horizontal = np.transpose(sobel_vertical)

    blurred_frame_float = np.float32(blurred_frame)

    sobel_vertical_frame = cv2.filter2D(blurred_frame_float, -1, sobel_vertical)
    sobel_horizontal_frame = cv2.filter2D(blurred_frame_float, -1, sobel_horizontal)

    sobel_final = np.sqrt(sobel_vertical_frame ** 2 + sobel_horizontal_frame ** 2)
    sobel_final_uint8 = cv2.convertScaleAbs(sobel_final)

    # Ex 8: binarize
    threshold = int(255 / 2)
    ret2, binarized_frame = cv2.threshold(sobel_final_uint8, threshold, 255, cv2.THRESH_BINARY)

    # Ex 9: get left/right marking coordinates
    binarized_frame_copy = binarized_frame.copy()
    binarized_frame_copy[:, :int(new_width * 0.05)] = 0
    binarized_frame_copy[:, int(new_width * 0.95):] = 0

    left_half = binarized_frame_copy[:, :int(new_width / 2)]
    right_half = binarized_frame_copy[:, int(new_width / 2):]

    left_points = np.argwhere(left_half > 0)
    right_points = np.argwhere(right_half > 0)

    left_ys = left_points[:, 0]
    left_xs = left_points[:, 1]

    right_ys = right_points[:, 0]
    right_xs = right_points[:, 1] + int(new_width / 2)

    # Ex 10: find and draw the lines
    if len(left_xs) >= 2:
        left_line = np.polynomial.polynomial.polyfit(left_xs, left_ys, deg=1)

        left_top_y = 0
        left_top_x = (left_top_y - left_line[0]) / left_line[1]

        left_bottom_y = new_height
        left_bottom_x = (left_bottom_y - left_line[0]) / left_line[1]

        if -10 ** 8 <= left_top_x <= 10 ** 8:
            left_top = int(left_top_x), int(left_top_y)
        if -10 ** 8 <= left_bottom_x <= 10 ** 8:
            left_bottom = int(left_bottom_x), int(left_bottom_y)

    if len(right_xs) >= 2:
        right_line = np.polynomial.polynomial.polyfit(right_xs, right_ys, deg=1)

        right_top_y = 0
        right_top_x = (right_top_y - right_line[0]) / right_line[1]

        right_bottom_y = new_height
        right_bottom_x = (right_bottom_y - right_line[0]) / right_line[1]

        if -10 ** 8 <= right_top_x <= 10 ** 8:
            right_top = int(right_top_x), int(right_top_y)
        if -10 ** 8 <= right_bottom_x <= 10 ** 8:
            right_bottom = int(right_bottom_x), int(right_bottom_y)

     # Ex 11: final visualization
    left_line_frame = np.zeros((new_height, new_width), dtype=np.uint8)
    cv2.line(left_line_frame, left_top, left_bottom, 255, 3)

    right_line_frame = np.zeros((new_height, new_width), dtype=np.uint8)
    cv2.line(right_line_frame, right_top, right_bottom, 255, 3)

    magic_matrix_inverse = cv2.getPerspectiveTransform(frame_bounds, trapezoid_bounds_float)

    left_line_warped = cv2.warpPerspective(left_line_frame, magic_matrix_inverse, (new_width, new_height))
    right_line_warped = cv2.warpPerspective(right_line_frame, magic_matrix_inverse, (new_width, new_height))

    left_line_points = np.argwhere(left_line_warped > 0)
    right_line_points = np.argwhere(right_line_warped > 0)

    final_frame = small_frame.copy()
    final_frame[left_line_points[:, 0], left_line_points[:, 1]] = (50, 50, 250)
    final_frame[right_line_points[:, 0], right_line_points[:, 1]] = (50, 250, 50)

    cv2.line(binarized_frame_copy, left_top, left_bottom, (200, 0, 0), 5)
    cv2.line(binarized_frame_copy, right_top, right_bottom, (100, 0, 0), 5)

    cv2.imshow('Final', final_frame)
    cv2.moveWindow('Final', 0, 500)
    cv2.imshow('Lines', binarized_frame_copy)
    cv2.moveWindow('Lines', 1400, 0)
    cv2.imshow('Binarized', binarized_frame)
    cv2.moveWindow('Binarized', 1050, 0)

    current_time = time.time()
    fps = 1 / (current_time - prev_time)
    prev_time = current_time
    print(f"FPS: {fps:.1f}")

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break


cam.release()
cv2.destroyAllWindows()