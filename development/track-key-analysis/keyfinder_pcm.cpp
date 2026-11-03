// DJAI adapter for libKeyFinder 2.2.8 (GPL-3.0-or-later).
// Upstream implementation is not copied. See README.md for source/build notices.
#include <keyfinder/keyfinder.h>
#include <keyfinder/audiodata.h>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <fstream>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>

static const char* labels[]={"A major","A minor","Bb major","Bb minor","B major","B minor",
    "C major","C minor","Db major","Db minor","D major","D minor","Eb major","Eb minor",
    "E major","E minor","F major","F minor","Gb major","Gb minor","G major","G minor",
    "Ab major","Ab minor","SILENCE"};
static std::uint64_t number(const char* text) {
    std::string s(text);if(s.empty()||s.size()>12||s.find_first_not_of("0123456789")!=std::string::npos)
        throw std::runtime_error("invalid argument");
    return std::stoull(s);
}
int main(int argc,char** argv) {
    try {
        if(argc!=5||!std::numeric_limits<float>::is_iec559||sizeof(float)!=4)throw std::runtime_error("format");
        const auto rate=number(argv[2]),channels=number(argv[3]),frames=number(argv[4]);
        if(rate<8000||rate>192000||channels<1||channels>2||frames==0||frames>rate*600)
            throw std::runtime_error("geometry");
        const auto count=frames*channels,bytes=count*4;
        if(count>std::numeric_limits<unsigned int>::max())throw std::runtime_error("size");
        std::ifstream input(argv[1],std::ios::binary|std::ios::ate);
        if(!input||input.tellg()<0||static_cast<std::uint64_t>(input.tellg())!=bytes)throw std::runtime_error("length");
        input.seekg(0);KeyFinder::AudioData audio;
        audio.setFrameRate(static_cast<unsigned int>(rate));audio.setChannels(static_cast<unsigned int>(channels));
        audio.addToSampleCount(static_cast<unsigned int>(count));
        for(std::uint64_t i=0;i<count;++i) {
            unsigned char raw[4];input.read(reinterpret_cast<char*>(raw),4);
            if(input.gcount()!=4)throw std::runtime_error("truncated");
            std::uint32_t bits=std::uint32_t(raw[0])|(std::uint32_t(raw[1])<<8)|(std::uint32_t(raw[2])<<16)|(std::uint32_t(raw[3])<<24);
            float value;std::memcpy(&value,&bits,4);
            if(!std::isfinite(value)||std::abs(value)>1e6f)throw std::runtime_error("nonfinite");
            audio.setSample(static_cast<unsigned int>(i),value);
        }
        if(input.peek()!=std::char_traits<char>::eof())throw std::runtime_error("extra data");
        KeyFinder::KeyFinder finder;int key=static_cast<int>(finder.keyOfAudio(audio));
        if(key<0||key>24)throw std::runtime_error("unknown enum");
        std::cout<<"{\"algorithm\":\"libKeyFinder\",\"version\":\"2.2.8\",\"commit\":\"b33b5a88e04a5182dd19c38c57762925631118fd\",\"enum\":"<<key
            <<",\"label\":\""<<labels[key]<<"\",\"sample_rate_hz\":"<<rate<<",\"channels\":"<<channels<<",\"frames\":"<<frames<<"}\n";
        return 0;
    } catch(...) {std::cerr<<"keyfinder_pcm_refused\n";return 1;}
}
