function fun(){
	
	var env = karate.env; // get java system property 'karate.env'
  	karate.log('karate.env system property was:', env);
  	var config = read('classpath:../data/environmentDetails.json');
  	
  	var bearerToken = 0
  	var loginwithtoken = 0;
  	var basicAuth = 1;
  	var mfa = 0
  	
  	if (basicAuth == 1) 
  	{
	  	
	  	var result = karate.callSingle('classpath:../configurations/basicAuth.feature@configure',config[env]);
		var token_name = config[env].auth.token_key_name;
		var res = result.response.data;
		config[env].token = res[token_name];
		config[env].token_type = config[env].auth.token_type;
	}
  	if (loginwithtoken == 1) 
  	{
	  	if (mfa == 1)
	  	{
	  		var result = karate.callSingle('classpath:../configurations/token.feature@configure',config[env]);		
	  	}
	  	else
	  	{
	  		var result = karate.callSingle('classpath:../configurations/token.feature@configurewomfa',config[env]);
		}
		var token_name = config[env].auth.token_key_name;
		var res = result.response.data;
		config[env].token = res[token_name];
		config[env].token_type = config[env].auth.token_type;
	}
	
	if (bearerToken == 1) 
  	{
	  	
	  	if (mfa == 1)
	  	{
	  		var result = karate.callSingle('classpath:../configurations/bearerToken.feature@configure',config[env]);
		}
	  	else
	  	{
	  		var result = karate.callSingle('classpath:../configurations/bearerToken.feature@configurewomfa',config[env]);
		}
		var result = karate.callSingle('classpath:../configurations/bearerToken.feature@configure',config[env]);
		var token_name = config[env].auth.token_key_name;
		var res = result.response.data;
		config[env].token = res[token_name];
		config[env].token_type = config[env].auth.token_type;
	}
	
	
	return config[env];
	
}