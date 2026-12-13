using System;
using System.Collections;
using System.Globalization;
using System.IO;
using UnityEngine;

namespace ERSim
{
    /// <summary>
    /// Scripted views from the command line, for screenshots and the demo video.
    ///
    ///   ERSim.exe -shots "out1.png,300,0,0,48,44,4,0|out2.png,300,0,40,30,12,13.6,4.6"
    ///
    /// Each entry: file, sim time (min), scenario index, yaw, pitch, distance, target x, target z,
    /// then optionally the seconds to play before the shot, the speed (multiple of real time:
    /// 1, 10, 60 or 600) and a caption shown at the bottom of the screen (no commas).
    /// A file name of "-" plays the view without saving a screenshot.
    ///
    ///   ERSim.exe -record frames -shots "..."
    ///
    /// also writes every frame as a JPEG to the folder "frames" at 30 frames per second of game
    /// time, independent of how fast the computer renders; join them with ffmpeg.
    /// The player quits after the last entry. Without -shots this component does nothing.
    /// </summary>
    public class Capture : MonoBehaviour
    {
        const int Fps = 30;

        ReplayController replay;
        ReplayUI ui;
        OrbitCamera orbit;

        string recordDir;
        int frame;
        string caption;
        GUIStyle captionStyle;

        public void Init(ReplayController replay, ReplayUI ui, OrbitCamera orbit)
        {
            this.replay = replay;
            this.ui = ui;
            this.orbit = orbit;
        }

        static string Arg(string[] args, string name)
        {
            int i = Array.IndexOf(args, name);
            return i >= 0 && i + 1 < args.Length ? args[i + 1] : null;
        }

        IEnumerator Start()
        {
            var args = Environment.GetCommandLineArgs();
            var shots = Arg(args, "-shots");
            if (shots == null) yield break;

            recordDir = Arg(args, "-record");
            if (recordDir != null)
            {
                Directory.CreateDirectory(recordDir);
                Time.captureFramerate = Fps;   // game time advances 1/30 s per rendered frame
            }

            yield return null;   // let the UI load its first scenario
            foreach (var shot in shots.Split('|'))
            {
                var f = shot.Split(',');
                if (f.Length < 8 || f.Length > 11) { Debug.LogError("ERSim: bad -shots entry: " + shot); continue; }
                float N(int k) => float.Parse(f[k], CultureInfo.InvariantCulture);

                ui.SelectScenario((int)N(2));
                replay.Seek(N(1));
                ui.SelectSpeed(f.Length > 9 ? N(9) : 10f);
                replay.Playing = true;
                orbit.Yaw = N(3);
                orbit.Pitch = N(4);
                orbit.Distance = N(5);
                orbit.Target = new Vector3(N(6), 0f, N(7));
                caption = f.Length > 10 ? f[10] : null;

                yield return new WaitForSeconds(f.Length > 8 ? N(8) : 1.5f);
                if (f[0] != "-")
                {
                    ScreenCapture.CaptureScreenshot(f[0]);
                    yield return null;
                    Debug.Log("ERSim: screenshot " + f[0]);
                }
            }
            recordDir = null;
            yield return new WaitForSeconds(0.5f);
            Application.Quit();
        }

        void LateUpdate()
        {
            if (recordDir != null) StartCoroutine(SaveFrame());
        }

        IEnumerator SaveFrame()
        {
            yield return new WaitForEndOfFrame();
            if (recordDir == null) yield break;
            var tex = ScreenCapture.CaptureScreenshotAsTexture();
            File.WriteAllBytes(Path.Combine(recordDir, $"f{frame++:D5}.jpg"), tex.EncodeToJPG(92));
            Destroy(tex);
        }

        void OnGUI()
        {
            if (string.IsNullOrEmpty(caption)) return;
            if (captionStyle == null)
                captionStyle = new GUIStyle(GUI.skin.box)
                {
                    fontSize = 24, fontStyle = FontStyle.Bold, alignment = TextAnchor.MiddleCenter,
                    wordWrap = true, padding = new RectOffset(18, 18, 10, 10),
                    normal = { textColor = Color.white },
                };
            float w = Mathf.Min(1100f, Screen.width - 40f);
            float h = captionStyle.CalcHeight(new GUIContent(caption), w);
            var r = new Rect((Screen.width - w) / 2f, Screen.height - h - 32f, w, h);
            GUI.depth = -10;
            GUI.Box(r, caption, captionStyle);
        }
    }
}
