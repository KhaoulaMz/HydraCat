<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>HydraCat Digital Twin</title>
    
</head>
<body>

<div class="container">

<h1>HydraCat Digital Twin</h1>

<p>
HydraCat Digital Twin is an advanced AI-powered marine surveillance and battery-aware intelligent monitoring system built with Flask.
It integrates real-time video feeds, LiDAR mapping, battery monitoring, and online machine learning dashboards into a unified control interface.
</p>

<h2>Core Features</h2>

<ul>
    <li>PC laptop camera integration (Camera 1) – Clean feed with advanced diagnostics</li>
    <li>Simulated underwater camera (Camera 2)</li>
    <li>Automatic LiDAR integration with <code>point.csv</code> loading and hidden mapping</li>
    <li>Real-time detection tracking</li>
    <li>Live video streaming</li>
    <li>Interactive dashboard with live system statistics</li>
    <li>Camera diagnostic and automatic recovery system</li>
</ul>

<h2>BESS Monitoring & Control</h2>

<p>
HydraCat integrates Battery Energy Storage System (BESS) intelligence for adaptive system behavior.
The monitoring dashboard enables control and supervision of HydraCat operations based on battery state.
</p>

<ul>
    <li>Real-time battery state monitoring</li>
    <li>Adaptive system performance control</li>
    <li>Energy-aware operational management</li>
</ul>

<p>
<strong>Monitoring & Control Dashboard:</strong><br>
<a href="http://localhost:5002/bess/monitoring">
http://localhost:5002/bess/monitoring
</a>
</p>

<h2>ML Engineering Dashboard (Online Learning Monitoring)</h2>

<p>
This engineering dashboard provides machine learning performance metrics for monitoring online learning processes.
It enables tracking of model adaptation, prediction accuracy, and system learning behavior in real time.
</p>

<ul>
    <li>Live ML performance metrics</li>
    <li>Online learning evaluation</li>
    <li>Model accuracy and loss tracking</li>
    <li>System intelligence diagnostics</li>
</ul>

<p>
<strong>Engineering ML Dashboard:</strong><br>
<a href="http://localhost:5002/bess/engineering">
http://localhost:5002/bess/engineering
</a>
</p>

<h2>Installation</h2>

<pre><code>pip install flask opencv-python numpy psutil ultralytics</code></pre>

<h2>Usage</h2>

<pre><code>python app.py</code></pre>

<h2>Access</h2>

<ul>
    <li><strong>Main Dashboard:</strong> <a href="http://localhost:5002">http://localhost:5002</a></li>
    <li><strong>LiDAR Hidden Map:</strong> <a href="http://localhost:5002/lidar/hidden">http://localhost:5002/lidar/hidden</a></li>
    <li><strong>BESS Monitoring:</strong> <a href="http://localhost:5002/bess/monitoring">http://localhost:5002/bess/monitoring</a></li>
    <li><strong>ML Engineering Dashboard:</strong> <a href="http://localhost:5002/bess/engineering">http://localhost:5002/bess/engineering</a></li>
</ul>

</div>

</body>
</html>
