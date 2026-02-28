'use client';

import TopBar from '../../components/layout/TopBar';
import ChatWidget from '../../components/ChatWidget';

export default function PlaygroundPage() {
    return (
        <>
            <TopBar title="Playground" subtitle="Preview and test your chatbot widget." />
            <div className="flex-1 flex items-center justify-center p-8">
                <ChatWidget
                    agentName="AI Support"
                    greeting={"Hi there 👋\n\nYou are now speaking with AI Support. How can I help?"}
                    position="inline"
                />
            </div>
        </>
    );
}
