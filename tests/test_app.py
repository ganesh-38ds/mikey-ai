import os
import shutil
import unittest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

import sys
import tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), "backend"))
import main
import backend.database as database


class MikeyAppTests(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp()
        self.test_db = os.path.join(self.test_dir, "test_mikey.db")
        self.orig_db_path = database.DB_PATH
        database.DB_PATH = self.test_db
        main.DB_PATH = self.test_db
        database.init_db()
        self.client = TestClient(main.app)

    def tearDown(self):
        database.DB_PATH = self.orig_db_path
        main.DB_PATH = self.orig_db_path
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_auth_and_preferences_lifecycle(self):
        # 1. Signup
        signup = self.client.post('/signup', json={'username': 'testuser', 'password': 'password123'})
        self.assertEqual(signup.status_code, 200)
        self.assertIn('session_id', signup.cookies)

        # 2. Get Current User Me
        me = self.client.get('/me')
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.json()['username'], 'testuser')

        # 3. Update Preferences
        prefs = self.client.post('/preferences', json={'lang': 'te', 'tts_enabled': False, 'voice_input_enabled': True})
        self.assertEqual(prefs.status_code, 200)
        self.assertEqual(prefs.json()['lang'], 'te')
        self.assertFalse(prefs.json()['tts_enabled'])

        # 4. History
        history = self.client.get('/history')
        self.assertEqual(history.status_code, 200)
        self.assertEqual(history.json()['conversations'], [])

        # 5. Logout
        logout = self.client.post('/logout')
        self.assertEqual(logout.status_code, 200)

        # 6. Me after logout should be 401
        me_after = self.client.get('/me')
        self.assertEqual(me_after.status_code, 401)

        # 7. Login again
        login = self.client.post('/login', json={'username': 'testuser', 'password': 'password123'})
        self.assertEqual(login.status_code, 200)

    @patch('backend.routes.call_ai_chat')
    def test_chat_and_threads_api(self, mock_ai):
        mock_ai.return_value = "Hello! I am Mikey executive assistant."
        
        # Signup user
        self.client.post('/signup', json={'username': 'threaduser', 'password': 'password123'})

        # Create thread
        t_create = self.client.post('/api/threads', json={'id': 'thread-001', 'title': 'Test Thread'})
        self.assertEqual(t_create.status_code, 200)

        # List threads
        t_list = self.client.get('/api/threads')
        self.assertEqual(t_list.status_code, 200)
        self.assertEqual(len(t_list.json()['threads']), 1)
        self.assertEqual(t_list.json()['threads'][0]['id'], 'thread-001')

        # Send chat message with thread_id & persona
        chat_res = self.client.post('/chat', json={
            'thread_id': 'thread-001',
            'message': 'Hello AI',
            'history': [],
            'lang': 'en',
            'persona': 'technical'
        })
        self.assertEqual(chat_res.status_code, 200)
        self.assertEqual(chat_res.json()['reply'], "Hello! I am Mikey executive assistant.")

        # Get thread messages
        msg_res = self.client.get('/api/threads/thread-001')
        self.assertEqual(msg_res.status_code, 200)
        messages = msg_res.json()['messages']
        self.assertEqual(len(messages), 2)
        self.assertEqual(messages[0]['content'], 'Hello AI')
        self.assertEqual(messages[1]['content'], "Hello! I am Mikey executive assistant.")

        # Update thread title
        up_res = self.client.put('/api/threads/thread-001', json={'title': 'Updated Title'})
        self.assertEqual(up_res.status_code, 200)

        # Delete thread
        del_res = self.client.delete('/api/threads/thread-001')
        self.assertEqual(del_res.status_code, 200)

        # Confirm deleted
        t_list_after = self.client.get('/api/threads')
        self.assertEqual(len(t_list_after.json()['threads']), 0)

    @patch('backend.routes.call_ai_chat')
    def test_document_upload_list_and_delete(self, mock_ai):
        mock_ai.return_value = "Analysis of document context completed."
        self.client.post('/signup', json={'username': 'docuser', 'password': 'password123'})

        # Upload TXT file
        test_content = b"Mikey is an executive AI platform built with FastAPI in 2026."
        files = {"file": ("mikey_info.txt", test_content, "text/plain")}
        up_res = self.client.post('/upload', files=files)
        self.assertEqual(up_res.status_code, 200)
        self.assertEqual(up_res.json()['filename'], 'mikey_info.txt')

        # List documents
        doc_list = self.client.get('/documents')
        self.assertEqual(doc_list.status_code, 200)
        docs = doc_list.json()['documents']
        self.assertEqual(len(docs), 1)
        self.assertEqual(docs[0]['filename'], 'mikey_info.txt')

        # Ask knowledge
        ask_res = self.client.post('/ask-knowledge', data={'question': 'What is Mikey?'})
        self.assertEqual(ask_res.status_code, 200)
        self.assertIn('answer', ask_res.json())

        # Analyze documents
        an_res = self.client.post('/analyze-documents')
        self.assertEqual(an_res.status_code, 200)
        self.assertIn('analysis', an_res.json())

        # Delete document
        doc_id = docs[0]['id']
        del_doc = self.client.delete(f'/documents/{doc_id}')
        self.assertEqual(del_doc.status_code, 200)

        # Verify empty list
        doc_list_after = self.client.get('/documents')
        self.assertEqual(len(doc_list_after.json()['documents']), 0)

    def test_reminders_and_analytics(self):
        self.client.post('/signup', json={'username': 'remuser', 'password': 'password123'})

        # Create reminder
        rem_res = self.client.post('/reminders', json={
            'title': 'Review Quarterly Budget',
            'scheduled_at': '2026-08-20 14:00',
            'description': 'Check Q3 numbers'
        })
        self.assertEqual(rem_res.status_code, 200)

        # List reminders
        get_rems = self.client.get('/reminders')
        self.assertEqual(get_rems.status_code, 200)
        rems = get_rems.json()['reminders']
        self.assertEqual(len(rems), 1)
        self.assertEqual(rems[0]['title'], 'Review Quarterly Budget')

        # Complete reminder
        comp_res = self.client.post(f"/reminders/{rems[0]['id']}/complete")
        self.assertEqual(comp_res.status_code, 200)

        # Log analytics event
        evt_res = self.client.post('/analytics/event', json={'event_type': 'test_event', 'metadata': 'meta_data'})
        self.assertEqual(evt_res.status_code, 200)

        # Admin stats & analytics
        stats = self.client.get('/admin/stats')
        self.assertEqual(stats.status_code, 200)
        self.assertGreaterEqual(stats.json()['user_count'], 1)
        self.assertEqual(stats.json()['reminder_count'], 1)

        an_list = self.client.get('/admin/analytics')
        self.assertEqual(an_list.status_code, 200)

    def test_tts_and_upload_chat_image(self):
        # TTS endpoint
        tts_res = self.client.get('/tts', params={'text': 'Hello **World**', 'lang': 'en'})
        self.assertEqual(tts_res.status_code, 200)
        self.assertEqual(tts_res.headers['content-type'], 'audio/mpeg')

        # Upload chat image endpoint
        png_bytes = b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82'
        files = {"file": ("test.png", png_bytes, "image/png")}
        img_res = self.client.post('/upload-chat-image', files=files)
        self.assertEqual(img_res.status_code, 200)
        self.assertTrue(img_res.json()['url'].startswith('/uploads/'))

    def test_clear_all_history(self):
        self.client.post('/signup', json={'username': 'clearuser', 'password': 'password123'})
        self.client.post('/api/threads', json={'id': 'th-clear', 'title': 'Clear Me'})
        
        clear_res = self.client.delete('/api/clear-history')
        self.assertEqual(clear_res.status_code, 200)

        t_list = self.client.get('/api/threads')
        self.assertEqual(len(t_list.json()['threads']), 0)

    def test_tenglish_helpers_and_preferences(self):
        import backend.routes as routes

        self.assertEqual(routes.normalize_lang_code('tenglish'), 'tenglish')
        self.assertEqual(routes.normalize_lang_code('te-en'), 'tenglish')
        self.assertEqual(routes.normalize_lang_code('te-IN'), 'te')
        self.assertEqual(routes.normalize_lang_code('en'), 'en')

        self.assertTrue(routes.detect_tenglish_request('Reply to madam in telugu in english letters'))
        self.assertTrue(routes.detect_tenglish_request('Can you explain in Tenglish?'))
        self.assertFalse(routes.detect_tenglish_request('Explain Python decorators in English'))

        self.assertEqual(routes.resolve_tts_voice('tenglish'), ('en-IN-PrabhatNeural', 'en'))
        self.assertEqual(routes.resolve_tts_voice('te'), ('te-IN-MohanNeural', 'te'))
        self.assertEqual(routes.resolve_tts_voice('en'), ('en-US-GuyNeural', 'en'))

        intent_wx = routes.universal_intent_router('hyderabad lo ee roju vaatavaranam ela undi')
        self.assertEqual(intent_wx['intent'], 'WEATHER')

        intent_teng = routes.universal_intent_router('reply in telugu transliteration')
        self.assertEqual(intent_teng['language'], 'tenglish')

        # Substrings like 'know', 'explain', 'wait', 'in april' should not trigger live web search
        non_live = routes.universal_intent_router('I know Python well, wait and explain recursion in april')
        self.assertFalse(non_live['requires_live_data'])

        live_news = routes.universal_intent_router('latest news today')
        self.assertTrue(live_news['requires_live_data'])

        world_news = routes.universal_intent_router('news in world wise')
        self.assertTrue(world_news['requires_live_data'])
        self.assertEqual(world_news['query'], 'world news')

        sample_rss = '''<?xml version="1.0" encoding="UTF-8"?>
        <rss><channel><item>
          <title>Global Summit Update - Reuters</title>
          <source>Reuters</source>
          <pubDate>Sat, 19 Dec 2026 04:00:00 GMT</pubDate>
          <link>https://news.google.com/rss/articles/abc</link>
          <description>&lt;a href="https://example.com"&gt;Global Summit Update&lt;/a&gt;</description>
        </item></channel></rss>'''
        parsed = routes._parse_google_news_rss_xml(sample_rss, max_items=5)
        self.assertEqual(len(parsed), 1)
        self.assertEqual(parsed[0]['source'], 'Reuters')
        self.assertEqual(parsed[0]['snippet'], 'Global Summit Update')

        teng_inst = routes.get_language_instruction('tenglish')
        self.assertIn('Neeku em help kavali?', teng_inst)
        self.assertIn('cheyyali (not cheyalsu)', teng_inst)
        self.assertTrue(routes._is_refusal_or_stuck_greeting('assistant', 'Nenu Mikey. Neeku em help kavali?'))
        self.assertTrue(routes._is_refusal_or_stuck_greeting('assistant', 'Hi! Nenu Mikey. Neeku em help kavali?'))
        self.assertFalse(routes._is_refusal_or_stuck_greeting('assistant', 'Domain name okkate raste saripodu, hosting kuda kavali.'))
        self.assertFalse(routes._is_refusal_or_stuck_greeting('user', 'Nenu Mikey. Neeku em help kavali?'))

        from backend.models import ChatRequest
        dedup_req = ChatRequest(
            message='only domain raste saripotundi',
            history=[],
            lang='tenglish',
            system_prompt='You are Mikey.\n\nCRITICAL LANGUAGE INSTRUCTION (TENGLISH / TELUGU TRANSLITERATION):\n- Use "Hi! Nenu Mikey. Neeku em help kavali?"'
        )
        assembled = routes.build_base_system_prompt(dedup_req, None, 'tenglish')
        self.assertEqual(assembled.count('Neeku em help kavali?'), 1)
        self.assertEqual(assembled.count('CRITICAL LANGUAGE INSTRUCTION (TENGLISH'), 1)

        self.client.post('/signup', json={'username': 'tenguser', 'password': 'password123'})
        prefs = self.client.post('/preferences', json={'lang': 'tenglish', 'tts_enabled': True, 'voice_input_enabled': True})
        self.assertEqual(prefs.status_code, 200)
        self.assertEqual(prefs.json()['lang'], 'tenglish')

    @patch('backend.routes.call_ai_chat')
    @patch('backend.routes.call_ai_chat_stream')
    def test_tenglish_chat_and_stream_prompts(self, mock_stream, mock_chat):
        mock_chat.return_value = "Hello Madam, nenu travelling lo unna."
        mock_stream.return_value = iter(["Hello ", "Madam, nenu travelling lo unna."])

        # 1. Explicit lang='tenglish' on /chat
        res1 = self.client.post('/chat', json={
            'message': 'Help me reply to madam',
            'lang': 'tenglish',
            'history': []
        })
        self.assertEqual(res1.status_code, 200)
        sys_inst1 = mock_chat.call_args.kwargs['system_instruction']
        self.assertIn('TENGLISH / TELUGU TRANSLITERATION', sys_inst1)

        # 2. Auto-detection from message when lang='en'
        res2 = self.client.post('/chat', json={
            'message': 'Reply to madam in telugu using english letters',
            'lang': 'en',
            'history': []
        })
        self.assertEqual(res2.status_code, 200)
        sys_inst2 = mock_chat.call_args.kwargs['system_instruction']
        self.assertIn('TENGLISH / TELUGU TRANSLITERATION', sys_inst2)

        # 3. /stream_chat with lang='tenglish'
        res3 = self.client.post('/stream_chat', json={
            'message': 'Explain Python in simple words',
            'lang': 'tenglish',
            'history': []
        })
        self.assertEqual(res3.status_code, 200)
        self.assertEqual(res3.text, "Hello Madam, nenu travelling lo unna.")
        stream_sys = mock_stream.call_args[0][1]
        self.assertIn('TENGLISH / TELUGU TRANSLITERATION', stream_sys)

    @patch('backend.routes.fetch_realtime_knowledge')
    @patch('backend.routes.call_ai_chat')
    @patch('backend.routes.call_ai_chat_stream')
    def test_voice_mode_chat_and_stream(self, mock_stream, mock_chat, mock_live):
        mock_live.return_value = [{'title': 'Sample News', 'source': 'News', 'link': 'https://example.com', 'snippet': 'Update'}]
        mock_chat.return_value = "Hey! Everything is going great, how can I help?"
        mock_stream.return_value = iter(["Hey! ", "Here is the live update in spoken form."])

        # 1. /chat with voice_mode=True
        res1 = self.client.post('/chat', json={
            'message': 'Hey Mikey how are you doing',
            'lang': 'en',
            'voice_mode': True,
            'history': []
        })
        self.assertEqual(res1.status_code, 200)
        sys_inst = mock_chat.call_args.kwargs['system_instruction']
        self.assertIn('REAL-TIME VOICE CONVERSATION MODE', sys_inst)

        # 2. /stream_chat with voice_mode=True and live data omits markdown **Sources:** block
        res2 = self.client.post('/stream_chat', json={
            'message': 'Tell me latest tech news today',
            'lang': 'tenglish',
            'voice_mode': True,
            'history': []
        })
        self.assertEqual(res2.status_code, 200)
        self.assertNotIn('**Sources:**', res2.text)
        stream_sys = mock_stream.call_args[0][1]
        self.assertIn('REAL-TIME VOICE CONVERSATION MODE', stream_sys)
        self.assertIn('TENGLISH / TELUGU TRANSLITERATION', stream_sys)

    @patch('backend.routes._fetch_weather_wttr')
    @patch('backend.routes._fetch_weather_owm')
    @patch('backend.routes._fetch_weather_openmeteo')
    def test_weather_endpoint_success_and_not_found(self, mock_meteo, mock_owm, mock_wttr):
        mock_meteo.return_value = {
            'city': 'China',
            'country': 'CN',
            'temp': 8,
            'feels_like': 6,
            'humidity': 62,
            'description': 'Clear Sky',
            'icon': '01d',
            'wind': 9,
        }
        ok_res = self.client.post('/weather', json={'city': 'china'})
        self.assertEqual(ok_res.status_code, 200)
        self.assertEqual(ok_res.json()['city'], 'China')
        self.assertEqual(ok_res.json()['country'], 'CN')

        mock_meteo.return_value = 'NOT_FOUND'
        mock_owm.return_value = 'NOT_FOUND'
        mock_wttr.return_value = None
        nf_res = self.client.post('/weather', json={'city': 'notarealcityxyz'})
        self.assertEqual(nf_res.status_code, 404)

        empty_res = self.client.post('/weather', json={'city': '   '})
        self.assertEqual(empty_res.status_code, 400)

    @patch('backend.routes.call_ai_chat')
    def test_analyze_documents_uses_latest_or_selected_doc(self, mock_ai):
        mock_ai.return_value = "Summary of selected certificate."
        self.client.post('/signup', json={'username': 'multidoc', 'password': 'password123'})

        up1 = self.client.post('/upload', files={'file': ('resume.txt', b'Old resume content for Naman Singh.', 'text/plain')})
        self.assertEqual(up1.status_code, 200)
        doc1_id = up1.json()['doc_id']

        up2 = self.client.post('/upload', files={'file': ('certificate.txt', b'Certificate of Participation awarded to Ganesh.', 'text/plain')})
        self.assertEqual(up2.status_code, 200)
        doc2_id = up2.json()['doc_id']
        self.assertNotEqual(doc1_id, doc2_id)

        # Default /analyze-documents should analyze ONLY the newest upload (certificate.txt), not resume.txt
        an_latest = self.client.post('/analyze-documents')
        self.assertEqual(an_latest.status_code, 200)
        self.assertEqual(an_latest.json()['filename'], 'certificate.txt')
        prompt_latest = mock_ai.call_args.args[0]
        self.assertIn('Certificate of Participation', prompt_latest)
        self.assertNotIn('Naman Singh', prompt_latest)

        # Passing explicit doc_id analyzes that specific document
        an_first = self.client.post('/analyze-documents', json={'doc_id': doc1_id})
        self.assertEqual(an_first.status_code, 200)
        self.assertEqual(an_first.json()['filename'], 'resume.txt')

    def test_image_vision_groq_base64_and_clean_fallback(self):
        import backend.routes as routes
        from PIL import Image
        import io

        img = Image.new('RGB', (64, 64), color=(20, 120, 200))
        buf = io.BytesIO()
        img.save(buf, format='JPEG')
        up = self.client.post('/upload-chat-image', files={'file': ('sample.jpg', buf.getvalue(), 'image/jpeg')})
        self.assertEqual(up.status_code, 200)
        img_url = up.json()['url']

        # Verify /uploads static mount serves uploaded images directly
        served = self.client.get(img_url)
        self.assertEqual(served.status_code, 200)

        # When Gemini is disabled, call_ai_chat converts /uploads/... into data:image/jpeg;base64 and calls Groq vision model
        mock_groq = MagicMock()
        mock_choice = MagicMock()
        mock_choice.message.content = "A blue square test image."
        mock_groq.chat.completions.create.return_value = MagicMock(choices=[mock_choice])

        with patch('backend.main.gemini_enabled', False), patch('backend.main.groq_client', mock_groq):
            reply = routes.call_ai_chat("What is in this image?", image_url=img_url)

        self.assertEqual(reply, "A blue square test image.")
        call_kwargs = mock_groq.chat.completions.create.call_args.kwargs
        self.assertEqual(call_kwargs['model'], 'meta-llama/llama-4-scout-17b-16e-instruct')
        sent_img = call_kwargs['messages'][1]['content'][1]['image_url']['url']
        self.assertTrue(sent_img.startswith('data:image/jpeg;base64,'))

        uploaded_path = os.path.join(routes.UPLOAD_DIR, img_url.split('/')[-1])
        if os.path.exists(uploaded_path):
            os.remove(uploaded_path)

    def test_free_ocr_plus_groq_summarizes_jpg_without_gemini(self):
        import backend.routes as routes
        from PIL import Image
        import io

        img = Image.new('RGB', (120, 60), color=(255, 255, 255))
        buf = io.BytesIO()
        img.save(buf, format='JPEG')
        up = self.client.post('/upload-chat-image', files={'file': ('resume_free.jpg', buf.getvalue(), 'image/jpeg')})
        self.assertEqual(up.status_code, 200)
        img_url = up.json()['url']

        mock_groq = MagicMock()
        mock_choice = MagicMock()
        mock_choice.message.content = "This is Ujjwal Jain's resume covering Python, React, and Paybee."

        def fake_create(**kwargs):
            if kwargs.get('model') == 'meta-llama/llama-4-scout-17b-16e-instruct':
                raise Exception("404 model_not_found")
            return MagicMock(choices=[mock_choice])

        mock_groq.chat.completions.create.side_effect = fake_create

        with patch('backend.main.gemini_enabled', False), \
             patch('backend.main.groq_client', mock_groq), \
             patch('backend.routes._extract_ocr_text_local', return_value="Ujjwal Jain\nSkills: Python, React\nPaybee"):
            reply = routes.call_ai_chat("Describe this resume", image_url=img_url)

        self.assertIn("Ujjwal Jain", reply)
        self.assertEqual(mock_groq.chat.completions.create.call_args.kwargs['model'], 'qwen/qwen3.8-27b')

        uploaded_path = os.path.join(routes.UPLOAD_DIR, img_url.split('/')[-1])
        if os.path.exists(uploaded_path):
            os.remove(uploaded_path)

    def test_stream_chat_client_ocr_fallback_without_gemini(self):
        import backend.routes as routes
        from PIL import Image
        import io

        img = Image.new('RGB', (120, 60), color=(255, 255, 255))
        buf = io.BytesIO()
        img.save(buf, format='JPEG')
        up = self.client.post('/upload-chat-image', files={'file': ('colab.jpg', buf.getvalue(), 'image/jpeg')})
        self.assertEqual(up.status_code, 200)
        img_url = up.json()['url']

        mock_groq = MagicMock()
        mock_choice = MagicMock()
        mock_choice.message.content = "Google Colab notebook Copy of Untitled3.ipynb showing Accuracy: 1.0 (100.0%)."

        def fake_create(**kwargs):
            if kwargs.get('model') == 'meta-llama/llama-4-scout-17b-16e-instruct':
                raise Exception("404 model_not_found")
            return MagicMock(choices=[mock_choice])

        mock_groq.chat.completions.create.side_effect = fake_create

        with patch('backend.main.gemini_enabled', False), \
             patch('backend.main.groq_client', mock_groq), \
             patch('backend.routes._extract_ocr_text_local', return_value=""):
            resp = self.client.post('/stream_chat', json={
                'message': 'Summarize this screenshot',
                'image_url': img_url,
                'image_ocr_text': 'Copy of Untitled3.ipynb\nAccuracy: 1.0\nAccuracy Percentage: 100.0',
                'lang': 'en',
                'history': []
            })

        self.assertEqual(resp.status_code, 200)
        self.assertIn("Untitled3.ipynb", resp.text)
        self.assertEqual(mock_groq.chat.completions.create.call_args.kwargs['model'], 'qwen/qwen3.8-27b')

        uploaded_path = os.path.join(routes.UPLOAD_DIR, img_url.split('/')[-1])
        if os.path.exists(uploaded_path):
            os.remove(uploaded_path)

    def test_free_image_generation_intent_and_fallback(self):
        import backend.routes as routes
        from PIL import Image
        import io

        self.assertEqual(routes.extract_image_gen_intent("can you generate images")["intent"], "IMAGE_CAPABILITY")
        self.assertEqual(routes.extract_image_gen_intent("generate an image of cute blue robot")["prompt"], "cute blue robot")
        self.assertEqual(routes.extract_image_gen_intent("generate bmw car")["prompt"], "bmw car")
        self.assertEqual(routes.extract_image_gen_intent("free fire logoo generate please")["prompt"], "free fire logo")
        self.assertEqual(routes.extract_image_gen_intent("cat image generate chee")["prompt"], "cat")
        self.assertEqual(routes.extract_image_gen_intent("cat pic pettu")["prompt"], "cat")
        self.assertEqual(routes.extract_image_gen_intent("generate chee cute dog")["prompt"], "cute dog")
        self.assertEqual(routes.extract_image_gen_intent("oka lion bomma geeyi")["intent"], "IMAGE_GENERATION")
        self.assertIsNone(routes.extract_image_gen_intent("how to generate images in python"))
        self.assertIsNone(routes.extract_image_gen_intent("create a reminder for tomorrow"))

        # Verify _call_groq_text_with_fallback cascades across Groq models cleanly
        mock_groq = MagicMock()
        mock_choice = MagicMock()
        mock_choice.message.content = "Fallback model worked."
        mock_groq.chat.completions.create.side_effect = [
            Exception("qwen busy"),
            MagicMock(choices=[mock_choice]),
        ]
        with patch('backend.main.groq_client', mock_groq):
            res = routes._call_groq_text_with_fallback([{"role": "user", "content": "hi"}])
        self.assertEqual(res, "Fallback model worked.")
        self.assertEqual(mock_groq.chat.completions.create.call_args.kwargs['model'], 'openai/gpt-oss-20b')

        # Capability reply over /stream_chat
        cap_resp = self.client.post('/stream_chat', json={'message': 'can you generate images', 'lang': 'en', 'history': []})
        self.assertEqual(cap_resp.status_code, 200)
        self.assertIn("100% free AI images", cap_resp.text)

        # Successful image fetch saved locally to /uploads/gen_*.jpg
        img = Image.new('RGB', (128, 128), color=(30, 120, 220))
        buf = io.BytesIO()
        img.save(buf, format='JPEG', quality=95)
        fake_bytes = buf.getvalue() + (b'\x00' * 2500)

        mock_http_client = MagicMock()
        mock_http_client.__enter__.return_value.get.return_value = MagicMock(
            status_code=200,
            headers={"content-type": "image/jpeg"},
            content=fake_bytes,
        )

        with patch('backend.routes._refine_image_prompt', return_value="cute blue robot"), \
             patch('backend.routes._generate_via_hf_flux', return_value=None), \
             patch('backend.routes.httpx.Client', return_value=mock_http_client):
            gen_resp = self.client.post('/chat', json={'message': 'generate an image of cute blue robot', 'lang': 'en', 'history': []})

        self.assertEqual(gen_resp.status_code, 200)
        reply_text = gen_resp.json()['reply']
        self.assertIn("![Generated Image](/uploads/gen_", reply_text)
        self.assertIn("[Download Image](/uploads/gen_", reply_text)

        # Clean up saved test image
        import re as _re
        m = _re.search(r'/uploads/(gen_[^\)]+)', reply_text)
        if m:
            saved_p = os.path.join(routes.UPLOAD_DIR, m.group(1))
            if os.path.exists(saved_p):
                os.remove(saved_p)

        # Non-square Pollinations "Busy right now" placeholder banners must be rejected by _save_generated_image_bytes
        rect_img = Image.new('RGB', (640, 480), color=(250, 240, 210))
        rect_buf = io.BytesIO()
        rect_img.save(rect_buf, format='JPEG', quality=95)
        self.assertIsNone(routes._save_generated_image_bytes(rect_buf.getvalue() + (b'\x00' * 2500), "image/jpeg", require_square=True))

        # /api/generate-image retry endpoint reuses generate_free_image
        with patch('backend.routes.generate_free_image', return_value=('/uploads/gen_retry.jpg', 'cute puppy')):
            retry_resp = self.client.post('/api/generate-image', json={'prompt': 'cute puppy'})
        self.assertEqual(retry_resp.status_code, 200)
        self.assertEqual(retry_resp.json()['url'], '/uploads/gen_retry.jpg')

        # Follow-up noun ("fish") right after an image generation routes cleanly to HF FLUX engine
        with patch('backend.routes._generate_via_hf_flux', return_value='/uploads/gen_flux_test.jpg'):
            fu_resp = self.client.post('/stream_chat', json={
                'message': 'fish',
                'lang': 'en',
                'history': [{'role': 'assistant', 'content': '[Generated an image earlier]'}]
            })
        self.assertEqual(fu_resp.status_code, 200)
        self.assertIn("![Generated Image](/uploads/gen_flux_test.jpg)", fu_resp.text)

        # If both HF FLUX and server-side Pollinations fetch hit 429, fall back to direct keyless Pollinations URL for browser loading
        mock_429_client = MagicMock()
        mock_429_client.__enter__.return_value.get.return_value = MagicMock(
            status_code=429,
            headers={"content-type": "text/plain"},
            content=b"rate limited",
        )
        with patch('backend.routes._refine_image_prompt', return_value="sunset beach"), \
             patch('backend.routes._generate_via_hf_flux', return_value=None), \
             patch('backend.routes.httpx.Client', return_value=mock_429_client):
            fb_resp = self.client.post('/stream_chat', json={'message': '/imagine sunset beach', 'lang': 'en', 'history': []})
        self.assertEqual(fb_resp.status_code, 200)
        self.assertIn("https://image.pollinations.ai/prompt/sunset%20beach", fb_resp.text)

    def test_knowledge_diagram_routes_to_edu_resources_not_ai_art(self):
        import backend.routes as routes

        # Educational/architecture picture requests must route to KNOWLEDGE_DIAGRAM, NEVER AI art
        self.assertIsNone(routes.extract_image_gen_intent("spark architecture picture"))
        routed = routes.universal_intent_router("spark architecture picture")
        self.assertEqual(routed["intent"], "KNOWLEDGE_DIAGRAM")
        self.assertEqual(routed["category"], "knowledge")
        self.assertIn("apache spark", routed["query"].lower())

        # Follow-up guard must NOT turn technical diagram prompts into AI art even right after an image turn
        req = routes.ChatRequest(
            message="spark architecture picture",
            history=[{"role": "assistant", "content": "[Generated an image earlier]"}],
        )
        resolved = routes.resolve_image_followup_intent(req, routed)
        self.assertEqual(resolved["intent"], "KNOWLEDGE_DIAGRAM")

        mock_resources = [
            {
                "title": "Apache Spark Architecture - GeeksforGeeks",
                "source": "GeeksforGeeks",
                "snippet": "Spark follows master-slave architecture with Driver and Executors.",
                "pubDate": "Study Resource",
                "link": "https://www.geeksforgeeks.org/apache-spark-architecture/",
            },
            {
                "title": "Apache Spark - Wikipedia",
                "source": "Wikipedia",
                "snippet": "Apache Spark is an open-source unified analytics engine.",
                "pubDate": "Wikipedia Knowledge Base",
                "link": "https://en.wikipedia.org/wiki/Apache_Spark",
            },
        ]
        stream_chunks = [
            "Apache Spark uses a Driver Program, Cluster Manager, and Executors.\n\n```mermaid\nflowchart TD\nA[\"Driver\"] --> B[\"Executors\"]\n```"
        ]
        with patch('backend.routes.fetch_realtime_knowledge', return_value=mock_resources), \
             patch('backend.routes.call_ai_chat_stream', return_value=iter(stream_chunks)):
            resp = self.client.post('/stream_chat', json={
                'message': 'spark architecture picture',
                'lang': 'tenglish',
                'history': [{'role': 'assistant', 'content': '[Generated an image earlier]'}]
            })

        self.assertEqual(resp.status_code, 200)
        self.assertIn("```mermaid", resp.text)
        self.assertIn("https://www.geeksforgeeks.org/apache-spark-architecture/", resp.text)


if __name__ == '__main__':
    unittest.main()
