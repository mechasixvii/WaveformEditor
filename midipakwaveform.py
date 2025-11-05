import pygame
import wave
import numpy as np
from scipy.interpolate import CubicSpline

linecurve = False

# Initialize pygame
pygame.init()

# Set up the display
grid_size = 512
screen = pygame.display.set_mode((grid_size, grid_size))
pygame.display.set_caption("Waveform Edit Tool")

# Load the background image
background = pygame.image.load("assets/midipakwaveform.jpg")
background = pygame.transform.scale(background, (grid_size, grid_size))
curvebutton = pygame.image.load("assets/smoov.jpg")
pointybutton = pygame.image.load("assets/pointy.jpg")

# Insets for drawing area
left_inset = 16
right_inset = 16  # Updated right inset
top_inset = 23
bottom_inset = 11

button_width = 37
button_height = 19
button_x = grid_size - button_width - 39  # 39 pixels from the right
button_y = 2  # 2 pixels from the top

curvebutton_x = grid_size - 123
curvebutton_y = 2

rect_width = 16
rect_height = grid_size  # 512 pixels tall
rect_x = grid_size - rect_width  # Position at the far right
rect_y = 0  # Start from the top

# Define drawing area dimensions
draw_area_x = left_inset
draw_area_y = top_inset
draw_area_width = grid_size - (left_inset + right_inset)
draw_area_height = grid_size - (top_inset + bottom_inset)
middle_y = 262

# Color definitions
BLACK = (0, 0, 0)
LIGHTGREY = (134, 134, 134)
DARKGREY = (33, 33, 33)

def scale_y_to_amplitude(y):
    value = ((y/draw_area_height)-0.5)*-2
    amplitude = int(32767*value)
    return amplitude

def remove_duplicate_x_values(points):
    unique_points = {}
    # Overwrite any duplicate X values with the most recent Y value
    for x, y in points:
        unique_points[x] = y

    # Convert back to a list of tuples and sort by X
    return sorted(unique_points.items())

def clamp(value, min_value, max_value):
    return max(min_value, min(value, max_value))

def interpolate_missing_values(sorted_points,linecurve1):
    if sorted_points:
        if linecurve1 == False:
            final_points =[]
            firstx = None
            firsty = None
            for point in sorted_points:
                firstx, firsty = point
                break
            
            lastx = None
            lasty = None
            for point in reversed(sorted_points):
                lastx, lasty = point
                break
            
            if firstx > 0:  # Allow firstx to be zero
                for missing in range(firstx, -1, -1):  # Descend from firstx to 0 (inclusive)
                    missingy = firsty + ((lasty - firsty) / (lastx - firstx-159)) * (missing - firstx)
                    sorted_points.append((missing, missingy))

            if lastx < 159:
                for missing in range(lastx + 1, 161):  # Ascend from lastx + 1 to 159 (inclusive)
                    missingy = lasty + ((firsty - lasty) / (firstx - lastx+159)) * (missing - lastx)
                    sorted_points.append((missing, missingy))


            firstx = None
            firsty = None
            lastx = None
            lasty = None

            sorted_points = remove_duplicate_x_values(sorted_points)
            sorted_points = sorted(sorted_points, key=lambda p: p[0])

            for i in range(len(sorted_points) - 1):
                x1, y1 = sorted_points[i]
                x2, y2 = sorted_points[i + 1]
                
                # Check if there is a gap between x1 and x2
                if x2 - x1 > 1:  # If there's a gap of more than one
                    firstx = x1  # Save the last valid x value
                    firsty = y1  # Save the last valid y value
                    
                    # Now find the first valid value after the gap
                    for j in range(i + 1, len(sorted_points)):
                        x3, y3 = sorted_points[j]
                        if x3 > x2:  # Found where the data resumes
                            lastx = x3  # Save the first valid x value after the gap
                            lasty = y3  # Save the first valid y value after the gap
                            for missing in range (firstx,lastx):
                                missingy = lasty + ((firsty-lasty)/(firstx-lastx)) * (missing-lastx)
                                final_points.append((missing,missingy))
                            break  # Exit the inner loop once found

                # If both firstx and lastx are found, you can break the outer loop too
                else:
                    final_points.append((x1,y1))
            final_points = remove_duplicate_x_values(final_points)
            final_points.sort(key=lambda p: p[0])

            return final_points

        if linecurve1 == True:
            final_points = []

            sorted_points.append((0, middle_y))
            sorted_points.append((159, middle_y))
            # Remove duplicate X values and sort
            sorted_points = remove_duplicate_x_values(sorted_points)
            sorted_points = sorted(sorted_points, key=lambda p: p[0])

            # Prepare X and Y arrays for spline interpolation
            x_values = [point[0] for point in sorted_points]
            y_values = [point[1] for point in sorted_points]

            # Create cubic spline
            cs = CubicSpline(x_values, y_values)

            # Iterate through sorted points to fill in gaps
            for i in range(len(sorted_points) - 1):
                x1, y1 = sorted_points[i]
                x2, y2 = sorted_points[i + 1]

                final_points.append((x1, y1))  # Add original point

                # If there's a gap, interpolate it
                if x2 - x1 > 1:
                    missing_x_values = range(x1 + 1, x2)
                    missing_y_values = cs(missing_x_values)
                    clamped_y_values = [clamp(y, 26, 20+draw_area_height) for y in missing_y_values]
                    final_points.extend(zip(missing_x_values, clamped_y_values))

            final_points.append(sorted_points[-1])  # Add the last point
            final_points = remove_duplicate_x_values(final_points)
            final_points.sort(key=lambda p: p[0])

            return final_points

    else:
        # Return an empty list if there are no points
        return []

def create_wav(points,linecurve1):
    sample_rate = 32000  # 32 kHz
    duration_ms = 5      # Duration of the sample in milliseconds
    num_samples = int(sample_rate * (duration_ms / 1000.0))
    
    if points:
        # Transform points before passing to interpolation
        transformed_points = [(int((x - 15) / 3), y) for x, y in points]

        # Sort points based on the transformed x values
        sorted_points = sorted(transformed_points, key=lambda p: p[0])

        # Call the interpolation function
        final_points = interpolate_missing_values(sorted_points,linecurve1)

        # Create a numpy array for the waveform
        waveform_data = np.zeros(num_samples, dtype=np.int16)  # 16-bit PCM format
        
        # Map final points to waveform, using your scaling function
        for x, y in final_points:
            # Clip to ensure the points fit in the number of samples
            if 0 <= x < num_samples:
                amplitude = scale_y_to_amplitude(y)
                waveform_data[x] = np.clip(amplitude, -32768, 32767)
        
        # Write the waveform to a .wav file
        with wave.open('output.wav', 'wb') as wav_file:
            wav_file.setnchannels(1)  # Mono
            wav_file.setsampwidth(2)  # 16-bit
            wav_file.setframerate(sample_rate)
            wav_file.writeframes(waveform_data.tobytes())

        for repeat in range(3000):
            pygame.mixer.init(frequency=sample_rate)  # Initialize mixer with the sample rate
            sound = pygame.mixer.Sound('output.wav')  # Load the .wav file
            sound.play()

# Function to draw the initial waveform line
def draw_initial_waveform():
    # Middle of the draw area
    # Draw the grey line (2 pixels thick)
    pygame.draw.line(screen, LIGHTGREY, (draw_area_x, middle_y), (draw_area_x + draw_area_width, middle_y), 2)


def snap_to_grid(x):
    snapped_x = round(x / 3) * 3  # Round to nearest multiple of 3
    return max(0, min(snapped_x, 492))  # Clamp to the range [0, 477]


# Function to draw the waveform
def draw_waveform(points,linecurve1):
    # Check if there are enough points to draw the waveform
    if points:
        points = remove_duplicate_x_values(points)
        transformed_points = [(int((x - 15) / 3), y) for x, y in points]
        interpolated_points = interpolate_missing_values(transformed_points,linecurve1)
        # Loop through the points array, drawing lines between each successive point
        for i in range(len(interpolated_points) - 1):
            x1, y1 = interpolated_points[i]
            x2, y2 = interpolated_points[i + 1]
            pygame.draw.line(screen, LIGHTGREY, ((x1*3+15), y1), ((x2*3+15), y2), 2)


# Main loop
running = True
drawing = False
points = []
button_clicked = False

while running:
    for event in pygame.event.get():

        if event.type == pygame.QUIT:
            running = False
        
        if event.type == pygame.QUIT:
            running = False
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_SPACE:
                # Toggle the linecurve variable
                linecurve = not linecurve

        pos = pygame.mouse.get_pos()

        # Handle drawing and removing points
        if event.type == pygame.MOUSEBUTTONDOWN:
            if (button_x <= pos[0] <= button_x + button_width) and (button_y <= pos[1] <= button_y + button_height):
                button_clicked = True
            
            if draw_area_x <= pos[0] <= draw_area_x + draw_area_width and \
               draw_area_y <= pos[1] <= draw_area_y + draw_area_height:
                snapped_x = snap_to_grid(pos[0])
                
                if event.button == 1:  # Left mouse button
                    for i, p in enumerate(points):
                        if p[0] == snapped_x:
                            points[i] = (snapped_x, pos[1])  # Replace with new Y value
                            last_clicked_point = (snapped_x, pos[1])
                            if linecurve==True:
                                points[i]= (477-snapped_x, 2*middle_y-pos[1])
                            break
                    else:
                        points.append((snapped_x, pos[1]))  # Add new point
                        if linecurve==True:
                            points.append((477-snapped_x, 2*middle_y-pos[1]))
                    draw_waveform(points,linecurve)

                elif event.button == 3:  # Right mouse button
                    points[:] = [p for p in points if p[0] != snapped_x]  # Remove points with the same snapped X value
                    if linecurve == True:
                        points[:] = [p for p in points if p[0] != 477-snapped_x]
                    screen.blit(background, (0, 0))  # Redraw the background
                    if linecurve == False:
                        screen.blit (pointybutton, (curvebutton_x, curvebutton_y))
                    if linecurve == True:            
                        screen.blit (curvebutton, (curvebutton_x, curvebutton_y))
                    draw_initial_waveform()
                    draw_waveform(points,linecurve)

        elif event.type == pygame.MOUSEBUTTONUP:
            drawing = False
            
        elif event.type == pygame.MOUSEMOTION:
            if draw_area_x <= pos[0] <= draw_area_x + draw_area_width and \
               draw_area_y <= pos[1] <= draw_area_y + draw_area_height:
                snapped_x = snap_to_grid(pos[0])
                if event.buttons[0] and linecurve == False:  # Left button down
                    for i, p in enumerate(points):
                        if p[0] == snapped_x:  # Same snapped X value found
                            points[i] = (snapped_x, pos[1])  # Replace Y value
                            break
                    else:
                        points.append((snapped_x, pos[1]))  # Add new point

                    draw_waveform(points,linecurve)

                elif event.buttons[2]:  # Right button down
                    points[:] = [p for p in points if p[0] != snapped_x]  # Remove point
                    if linecurve == True:
                        points[:] = [p for p in points if p[0] != 477-snapped_x]
                    screen.blit(background, (0, 0))  # Redraw the background
                    if linecurve == False:
                        screen.blit (pointybutton, (curvebutton_x, curvebutton_y))
                    if linecurve == True:            
                        screen.blit (curvebutton, (curvebutton_x, curvebutton_y))
                    draw_initial_waveform()
                    draw_waveform(points,linecurve)

    screen.blit(background, (0, 0))
    if linecurve == False:
        screen.blit (pointybutton, (curvebutton_x, curvebutton_y))
    if linecurve == True:            
        screen.blit (curvebutton, (curvebutton_x, curvebutton_y))

    if not points:
        draw_initial_waveform()

    draw_waveform(points,linecurve)

    if button_clicked:
        create_wav(points,linecurve)
        button_clicked = False

    pygame.draw.rect(screen, BLACK, (rect_x, rect_y, rect_width, rect_height))
    pygame.draw.rect(screen, BLACK, (0, top_inset, rect_width, rect_height-top_inset))

    pygame.display.flip()


# Quit pygame
pygame.quit()
